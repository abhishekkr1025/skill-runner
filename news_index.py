"""Own news index: RSS feeds -> SQLite full-text search.

    python news_index.py check-feeds      # which feeds in feeds.json actually work
    python news_index.py ingest           # fetch all feeds, store new articles
    python news_index.py search "query"   # test a search
"""
import argparse
import calendar
import html
import json
import re
import sqlite3
from datetime import datetime, timedelta, timezone

import feedparser
import requests

from config import (DB_PATH, FEEDS_FILE, KEEP_DAYS, RESULTS_PER_QUERY,
                    SEARCH_DAYS)

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; HallabolSkillRunner/0.1)"}
STOPWORDS = {
    "the", "and", "for", "with", "from", "that", "this", "after", "over", "into",
    "will", "has", "have", "are", "was", "were", "its", "their", "about", "news",
    "latest", "today", "amid", "new", "says", "said", "week", "day",
}
ISO = "%Y-%m-%dT%H:%M:%S"


def connect(path=None):
    db = sqlite3.connect(path or DB_PATH)
    db.execute("""CREATE TABLE IF NOT EXISTS articles (
        url TEXT PRIMARY KEY, title TEXT, summary TEXT, source TEXT, published TEXT)""")
    db.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS articles_fts
        USING fts5(url UNINDEXED, title, summary)""")
    return db


def _clean(text):
    text = html.unescape(re.sub(r"<[^>]+>", " ", text or ""))
    return re.sub(r"\s+", " ", text).strip()


def _published(entry):
    stamp = entry.get("published_parsed") or entry.get("updated_parsed")
    if stamp:
        return datetime.fromtimestamp(calendar.timegm(stamp), timezone.utc).strftime(ISO)
    return datetime.now(timezone.utc).strftime(ISO)


def ingest_feed(db, source, parsed):
    """Store new entries of one parsed feed. Returns how many were new."""
    added = 0
    oldest = (datetime.now(timezone.utc) - timedelta(days=KEEP_DAYS)).strftime(ISO)
    for entry in parsed.entries:
        if _published(entry) < oldest:
            continue
        url = entry.get("link", "").strip()
        title = _clean(entry.get("title", ""))
        if not url or not title:
            continue
        if db.execute("SELECT 1 FROM articles WHERE url = ?", (url,)).fetchone():
            continue
        summary = _clean(entry.get("summary", ""))[:600]
        db.execute("INSERT INTO articles VALUES (?, ?, ?, ?, ?)",
                   (url, title, summary, source, _published(entry)))
        db.execute("INSERT INTO articles_fts VALUES (?, ?, ?)", (url, title, summary))
        added += 1
    return added


def prune(db):
    cutoff = (datetime.now(timezone.utc) - timedelta(days=KEEP_DAYS)).strftime(ISO)
    old = [r[0] for r in db.execute("SELECT url FROM articles WHERE published < ?", (cutoff,))]
    for url in old:
        db.execute("DELETE FROM articles WHERE url = ?", (url,))
        db.execute("DELETE FROM articles_fts WHERE url = ?", (url,))
    return len(old)


def load_feeds():
    return json.loads(FEEDS_FILE.read_text(encoding="utf-8"))


def fetch_feed(url):
    response = requests.get(url, headers=HEADERS, timeout=30)
    response.raise_for_status()
    return feedparser.parse(response.content)


def ingest_all():
    db = connect()
    total = 0
    for feed in load_feeds():
        try:
            added = ingest_feed(db, feed["source"], fetch_feed(feed["url"]))
            total += added
            print(f"  {feed['source']}: +{added}")
        except Exception as exc:
            print(f"  {feed['source']}: FAILED ({exc})")
    removed = prune(db)
    db.commit()
    print(f"Added {total} new articles, pruned {removed} old ones")


def check_feeds():
    for feed in load_feeds():
        try:
            parsed = fetch_feed(feed["url"])
            count = len(parsed.entries)
            latest = max((_published(e) for e in parsed.entries), default="-")
            status = "OK  " if count else "EMPTY"
            print(f"{status} {feed['source']}: {count} items, latest {latest}")
        except Exception as exc:
            print(f"FAIL {feed['source']}: {exc}")


def _tokens(query):
    words = re.findall(r"[a-z0-9]+", query.lower())
    return list(dict.fromkeys(w for w in words if len(w) > 2 and w not in STOPWORDS))


def search(query, db=None, days=SEARCH_DAYS, limit=RESULTS_PER_QUERY):
    tokens = _tokens(query)
    if not tokens:
        return []
    own_db = db is None
    db = db or connect()
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).strftime(ISO)
    match = " OR ".join(f'"{t}"' for t in tokens)
    rows = db.execute(
        """SELECT a.url, a.title, a.summary, a.source, a.published,
                  bm25(articles_fts, 0.0, 3.0, 1.0) AS score
           FROM articles_fts JOIN articles a ON a.url = articles_fts.url
           WHERE articles_fts MATCH ? AND a.published >= ?
           ORDER BY score LIMIT 60""",
        (match, cutoff)).fetchall()
    if own_db:
        db.close()

    need = min(2, len(tokens))
    scored = []
    for url, title, summary, source, published, score in rows:
        haystack = f"{title} {summary}".lower()
        hits = sum(1 for t in tokens if t in haystack)
        if hits >= need:
            scored.append((-hits, score, {"title": title, "url": url, "published": published,
                                          "snippet": f"{summary} ({source}, {published[:10]})"}))
    scored.sort(key=lambda row: (row[0], row[1]))
    return [row[2] for row in scored[:limit]]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["ingest", "check-feeds", "search"])
    parser.add_argument("query", nargs="?", default="")
    args = parser.parse_args()
    if args.command == "ingest":
        ingest_all()
    elif args.command == "check-feeds":
        check_feeds()
    else:
        for result in search(args.query):
            print(f"- {result['title']}\n  {result['url']}\n  {result['snippet']}")