"""Skill-runner worker service. One GPU, so one worker thread runs everything in order.

    export SKILL_RUNNER_API_KEY=...        (required, the service refuses to start without it)
    uvicorn service:app --host 0.0.0.0 --port 5012
"""
import copy
import io
import json
import os
import queue
import re
import secrets
import threading
import time
import uuid
import zipfile
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, Optional

import requests
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import PlainTextResponse, Response
from pydantic import BaseModel

import news_index
import pipeline
from config import BASE_DIR, DEFAULT_MODEL, OLLAMA_URL, SKILLS_DIR
from parse_listing import parse_listing

API_KEY = os.getenv("SKILL_RUNNER_API_KEY", "")
JOBS_DIR = Path(os.getenv("JOBS_DIR", BASE_DIR / "jobs"))
INGEST_EVERY_MINUTES = int(os.getenv("INGEST_EVERY_MINUTES", "30"))
MAX_ITEMS = 40

JOBS = {}
LOCK = threading.RLock()
TASKS = queue.Queue()
STATE = {"last_ingest": None, "last_ingest_error": None, "current": None}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def job_dir(job_id):
    return JOBS_DIR / job_id


def save_job(job):
    """Write job.json atomically. Call with LOCK held."""
    path = job_dir(job["id"]) / "job.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(job, indent=4, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def recompute_status(job):
    statuses = [i["status"] for i in job["items"] if i["status"] != "skipped"]
    if "running" in statuses or ("queued" in statuses and "done" in statuses):
        job["status"] = "running"
    elif "queued" in statuses:
        job["status"] = "queued"
    elif statuses and all(s == "done" for s in statuses):
        job["status"] = "done"
    elif statuses and all(s == "cancelled" for s in statuses):
        job["status"] = "cancelled"
    elif "done" in statuses:
        job["status"] = "partial"
    else:
        job["status"] = "failed"


def summary(job):
    counts = {}
    for item in job["items"]:
        counts[item["status"]] = counts.get(item["status"], 0) + 1
    return {"id": job["id"], "created_at": job["created_at"], "skill": job["skill"],
            "model": job["model"], "mode": job["mode"], "status": job["status"], "counts": counts}


# ---------------------------------------------------------------- worker

def run_ingest():
    STATE["current"] = "refreshing news index"
    try:
        news_index.ingest_all()
        STATE["last_ingest"] = now()
        STATE["last_ingest_error"] = None
    except Exception as exc:
        STATE["last_ingest_error"] = str(exc)


def process_item(job_id, pos):
    with LOCK:
        job = JOBS.get(job_id)
        if not job or pos >= len(job["items"]) or job["items"][pos]["status"] != "queued":
            return
        item = job["items"][pos]
        item["status"] = "running"
        item["started_at"] = now()
        recompute_status(job)
        save_job(job)
        listing_item = {"index": item["index"], "headline": item["headline"],
                        "text": item["text"], "story_type": item["story_type"]}
        skill, model, mode = job["skill"], job["model"], job["mode"]
    STATE["current"] = f"{job_id} item {item['index']}"
    try:
        result = pipeline.run_item(listing_item, skill, model, mode=mode,
                                   out_dir=job_dir(job_id) / "articles")
    except Exception as exc:
        result = {"status": "failed", "error": str(exc)}
    with LOCK:
        item["status"] = result.get("status", "failed")
        item["error"] = result.get("error")
        item["finished_at"] = now()
        for key in ("file", "words", "warnings", "removed", "check_by_hand",
                    "removed_sentences", "review_sentences", "queries", "source_urls"):
            if key in result:
                item[key] = result[key]
        recompute_status(job)
        save_job(job)


def worker_loop():
    while True:
        task = TASKS.get()
        try:
            if task[0] == "ingest":
                run_ingest()
            else:
                process_item(task[1], task[2])
        except Exception as exc:
            print(f"worker error: {exc}")
        finally:
            STATE["current"] = None
            TASKS.task_done()


def scheduler_loop():
    while True:
        TASKS.put(("ingest",))
        time.sleep(INGEST_EVERY_MINUTES * 60)


def load_jobs():
    """Reload saved jobs after a restart and requeue anything that was unfinished."""
    for path in sorted(JOBS_DIR.glob("*/job.json")):
        job = json.loads(path.read_text(encoding="utf-8"))
        JOBS[job["id"]] = job
        for pos, item in enumerate(job["items"]):
            if item["status"] == "running":
                item["status"] = "queued"
            if item["status"] == "queued":
                TASKS.put(("item", job["id"], pos))
        recompute_status(job)
        save_job(job)


@asynccontextmanager
async def lifespan(app):
    if not API_KEY:
        raise RuntimeError("Set SKILL_RUNNER_API_KEY before starting the service")
    JOBS_DIR.mkdir(parents=True, exist_ok=True)
    load_jobs()
    threading.Thread(target=worker_loop, daemon=True).start()
    threading.Thread(target=scheduler_loop, daemon=True).start()
    yield


app = FastAPI(title="Hallabol skill runner", lifespan=lifespan)


def require_key(x_api_key: str = Header(default="")):
    if not secrets.compare_digest(x_api_key.encode(), API_KEY.encode()):
        raise HTTPException(status_code=401, detail="Invalid API key")


def find(job_id, n):
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="No such job")
    if n < 1 or n > len(job["items"]):
        raise HTTPException(status_code=404, detail="No such item")
    return job, job["items"][n - 1]


def article_path(job_id, item):
    return job_dir(job_id) / "articles" / item["file"] if item.get("file") else None


# ---------------------------------------------------------------- API

class PreviewRequest(BaseModel):
    listing_text: str


class JobRequest(BaseModel):
    skill: str
    listing_text: str
    model: Optional[str] = None
    mode: Literal["national", "ncr"] = "national"
    selected: Optional[list[int]] = None   # 1-based item numbers to run; None = all
    refresh_index: bool = True


class MarkdownBody(BaseModel):
    markdown: str

class ImportedBody(BaseModel):
    post_id: int | str


def read_skill_meta(path):
    text = path.read_text(encoding="utf-8")
    meta = {}
    front = re.match(r"^---\n(.*?)\n---", text, re.S)
    if front:
        for line in front.group(1).splitlines():
            if ":" in line and not line.startswith(" "):
                key, value = line.split(":", 1)
                meta[key.strip()] = value.strip()
    return {"id": path.parent.name, "name": meta.get("name", path.parent.name),
            "description": meta.get("description", "")[:300]}


@app.get("/health")
def health():
    return {"status": "ok", "queue": TASKS.qsize(), "working_on": STATE["current"],
            "last_ingest": STATE["last_ingest"], "last_ingest_error": STATE["last_ingest_error"]}


@app.get("/skills", dependencies=[Depends(require_key)])
def list_skills():
    return [read_skill_meta(p) for p in sorted(SKILLS_DIR.glob("*/SKILL.md"))]


@app.get("/models", dependencies=[Depends(require_key)])
def list_models():
    try:
        tags = requests.get(f"{OLLAMA_URL}/api/tags", timeout=10).json().get("models", [])
        names = [m["name"] for m in tags]
    except Exception:
        names = []
    return {"default": DEFAULT_MODEL, "available": names}


@app.post("/listing/preview", dependencies=[Depends(require_key)])
def preview_listing(req: PreviewRequest):
    items = parse_listing(req.listing_text)
    return [{"index": i["index"], "headline": i["headline"], "story_type": i["story_type"]}
            for i in items]


@app.post("/jobs", dependencies=[Depends(require_key)])
def create_job(req: JobRequest):
    if not (SKILLS_DIR / req.skill / "SKILL.md").exists():
        raise HTTPException(status_code=404, detail="Unknown skill")
    items = parse_listing(req.listing_text)
    if not items:
        raise HTTPException(status_code=400, detail="No items found in the listing")
    if len(items) > MAX_ITEMS:
        raise HTTPException(status_code=400, detail=f"Listing has more than {MAX_ITEMS} items")
    selected = set(req.selected) if req.selected is not None else {i["index"] for i in items}
    if not selected & {i["index"] for i in items}:
        raise HTTPException(status_code=400, detail="No items selected")

    job_id = uuid.uuid4().hex[:12]
    job = {"id": job_id, "created_at": now(), "skill": req.skill,
           "model": req.model or DEFAULT_MODEL, "mode": req.mode, "status": "queued",
           "items": [{"index": i["index"], "headline": i["headline"], "story_type": i["story_type"],
                      "text": i["text"],
                      "status": "queued" if i["index"] in selected else "skipped"}
                     for i in items]}
    with LOCK:
        (job_dir(job_id) / "articles").mkdir(parents=True)
        JOBS[job_id] = job
        recompute_status(job)
        save_job(job)
        if req.refresh_index:
            TASKS.put(("ingest",))
        for pos, item in enumerate(job["items"]):
            if item["status"] == "queued":
                TASKS.put(("item", job_id, pos))
    return summary(job)


@app.get("/jobs", dependencies=[Depends(require_key)])
def list_jobs(limit: int = 20):
    with LOCK:
        ordered = sorted(JOBS.values(), key=lambda j: j["created_at"], reverse=True)
        return [summary(j) for j in ordered[:limit]]


@app.get("/jobs/{job_id}", dependencies=[Depends(require_key)])
def get_job(job_id: str):
    with LOCK:
        find(job_id, 1)
        job = copy.deepcopy(JOBS[job_id])
    for item in job["items"]:
        for heavy in ("text", "removed_sentences", "review_sentences", "queries", "source_urls"):
            item.pop(heavy, None)
    return job


@app.get("/jobs/{job_id}/items/{n}", dependencies=[Depends(require_key)])
def get_item(job_id: str, n: int):
    with LOCK:
        job, item = find(job_id, n)
        data = copy.deepcopy(item)
    path = article_path(job_id, data)
    data["markdown"] = path.read_text(encoding="utf-8") if path and path.exists() else None
    return data


@app.get("/jobs/{job_id}/items/{n}/markdown", dependencies=[Depends(require_key)])
def get_markdown(job_id: str, n: int):
    with LOCK:
        job, item = find(job_id, n)
        path = article_path(job_id, item)
    if not path or not path.exists():
        raise HTTPException(status_code=404, detail="Article not ready")
    return PlainTextResponse(path.read_text(encoding="utf-8"), media_type="text/markdown")


@app.put("/jobs/{job_id}/items/{n}/markdown", dependencies=[Depends(require_key)])
def save_markdown(job_id: str, n: int, body: MarkdownBody):
    """Save an editor's corrected version of an article."""
    with LOCK:
        job, item = find(job_id, n)
        path = article_path(job_id, item)
        if not path or not path.exists():
            raise HTTPException(status_code=404, detail="Article not ready")
        path.write_text(body.markdown, encoding="utf-8")
        item["edited"] = True
        item["words"] = len(body.markdown.split())
        save_job(job)
    return {"saved": True}


@app.get("/jobs/{job_id}/download", dependencies=[Depends(require_key)])
def download_all(job_id: str):
    """Zip of every finished article, ready for the bulk markdown import."""
    with LOCK:
        job, _ = find(job_id, 1)
        files = [article_path(job_id, i) for i in job["items"] if i["status"] == "done"]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            if path and path.exists():
                archive.write(path, arcname=path.name)
    return Response(buffer.getvalue(), media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="{job_id}.zip"'})


@app.post("/jobs/{job_id}/items/{n}/retry", dependencies=[Depends(require_key)])
def retry_item(job_id: str, n: int):
    with LOCK:
        job, item = find(job_id, n)
        if item["status"] in ("running", "queued"):
            raise HTTPException(status_code=409, detail="Item is already queued or running")
        item["status"] = "queued"
        for key in ("error", "file", "started_at", "finished_at", "edited", "imported_post_id"):
            item.pop(key, None)
        recompute_status(job)
        save_job(job)
        TASKS.put(("item", job_id, n - 1))
        return summary(job)


@app.post("/jobs/{job_id}/cancel", dependencies=[Depends(require_key)])
def cancel_job(job_id: str):
    with LOCK:
        job, _ = find(job_id, 1)
        for item in job["items"]:
            if item["status"] == "queued":
                item["status"] = "cancelled"
        recompute_status(job)
        save_job(job)
        return summary(job)