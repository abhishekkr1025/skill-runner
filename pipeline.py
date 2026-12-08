import re
from datetime import date
from pathlib import Path

import llm
import tools
from config import (MAX_SOURCES, OUTPUT_DIR, QUERIES_PER_STORY, SKILLS_DIR)

STORY_TYPE_NOTE = {
    "day_ahead": "DAY AHEAD item: the event has not happened yet. Write a preview "
                 "(context, stakes, who is involved, what is expected).",
    "follow_up": "FOLLOW UP item: the event has already happened. Write a completed-event "
                 "report (what happened, in what order, outcome first).",
}

# The skill was written for an agent with live search and file tools.
# In this pipeline the code does the research, so the model must ignore those parts.
PIPELINE_OVERRIDE = """

---
PIPELINE RULES (these override anything above about searching, tools or files):
- Research is already done. Do not search and do not call tools.
- The FACTS block in the user message is the ONLY allowed source of facts.
  Every name, designation, number, date, place and quote must come from it.
- If the FACTS are thin, write a shorter, plainer article. Never pad or guess.
- Never write a quote unless the exact words appear in FACTS.
- Match tense to FACTS. If FACTS say something is scheduled or will happen, do not write that it
  happened. Never give a person an action that FACTS attribute to someone else, and never merge
  events from different days into one.
- Today's date is in the user message. Anything dated after today has NOT happened yet: use
  "will" for it and never write that it was delivered, attended or concluded. If an event is
  still under way, say it is under way.
- Sources are listed with publish times. If they disagree about the status of an event, trust the
  most recently published one.
- Leave out any section (for example Reactions or Background) for which FACTS contain no real
  material. Reactions need named people saying something in FACTS.
- A section with no supporting facts gets one short plain sentence built only from FACTS (for
  example a scheduled end date). Never write generic closing lines about commitment, importance,
  the way forward or "the focus remains".
- Output only the finished markdown file: the YAML metadata block first, then the article.
  The last line of the file is the last line of the article. Never add notes about the article,
  SEO, the rules or the facts. No commentary before or after, no code fences.
"""

# Filler phrases small models add when they have nothing to say. Sentences with these are deleted.
FLUFF = re.compile("|".join([
    r"widespread attention", r"seen as (?:a )?(?:crucial|significant|important|key)",
    r"significant gathering", r"roadmap", r"underscores?", r"commitment to",
    r"pav(?:e|es|ing) the way", r"(?:crucial|important|key|vital) steps?", r"focus (?:will|remains)",
    r"seamless", r"overall security", r"platform for discussing", r"testament to",
    r"significant (?:step|milestone|move|moment)", r"\bmarks? a\b", r"in the coming (?:days|weeks|months)",
]), re.I)
DATELINE = re.compile(r"^[A-Z][A-Z0-9 .,'/-]+:\s*$")

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
          "september", "october", "november", "december"]
DATE_RE = re.compile(r"\b(%s)\s+(\d{1,2})\b|\b(\d{1,2})\s+(%s)\b" % ("|".join(MONTHS), "|".join(MONTHS)),
                     re.I)
PAST_WORDS = re.compile(r"\b(?:concluded|ended|delivered|addressed|attended|inaugurated|completed|"
                        r"wrapped up|visited|commenced)\b", re.I)


def describes_future_as_past(sentence, today):
    """True if a sentence puts a date after today next to a past-tense event verb."""
    if not PAST_WORDS.search(sentence):
        return False
    for m in DATE_RE.finditer(sentence):
        month = (m.group(1) or m.group(4)).lower()
        day = int(m.group(2) or m.group(3))
        try:
            when = date(today.year, MONTHS.index(month) + 1, day)
        except ValueError:
            continue
        if when > today:
            return True
    return False


def load_skill(skill_name):
    path = SKILLS_DIR / skill_name / "SKILL.md"
    text = path.read_text(encoding="utf-8")
    # Drop the YAML frontmatter, the model only needs the instructions
    return re.sub(r"^---.*?---\s*", "", text, count=1, flags=re.S)


def plan_queries(story, model, today):
    system = "You help a news researcher. Reply with JSON only."
    user = (f"Today's date: {today.isoformat()}\n"
            f"Story: {story}\n\n"
            "Do not put a year in a query unless the story itself names one. "
            f"Return JSON like {{\"queries\": [...]}} with {QUERIES_PER_STORY} short web search "
            "queries (3 to 8 words each) likely to find authoritative, recent reporting on this story.")
    try:
        queries = llm.chat_json(system, user, model=model).get("queries", [])
        queries = [q for q in queries if isinstance(q, str) and q.strip()]
    except Exception:
        queries = []
    return queries[:QUERIES_PER_STORY] or [story[:100]]


def gather_sources(queries):
    seen = set()
    sources = []
    for query in queries:
        try:
            results = tools.web_search(query)
        except Exception as exc:
            print(f"  search failed for '{query}': {exc}")
            continue
        for result in results:
            if result["url"] in seen or len(sources) >= MAX_SOURCES:
                continue
            seen.add(result["url"])
            text = tools.web_fetch(result["url"])
            if len(text) < 300:
                # Fall back to the search snippet when the page cannot be read
                text = result.get("snippet", "")
            if len(text) < 100:
                continue
            sources.append({"title": result["title"], "url": result["url"], "text": text,
                            "published": result.get("published", "")})
    return sources


def extract_facts(story, source, model):
    system = ("You extract facts for a news desk. Use ONLY the SOURCE text. Add nothing from memory. "
              "Output one fact per line, each starting with '- '. Include full names with designations, "
              "figures, dates, places and outcomes. Keep every date and the exact tense of the source: "
              "'will attend' is not 'attended'. Say who did what, and on which day, in the same line. "
              "Never merge facts from different days. Rephrase in your own words, do not copy sentences. "
              "If the source is not about this story, output exactly NONE.")
    user = f"STORY: {story}\n\nSOURCE:\n{source['text']}"
    facts = llm.chat(system, user, model=model, temperature=0.1).strip()
    return "" if facts.upper().startswith("NONE") else facts


def draft_article(skill_text, item, facts_block, mode, today, model):
    system = skill_text + PIPELINE_OVERRIDE
    mode_note = ("Hyperlocal/NCR mode applies." if mode == "ncr"
                 else "Standard national mode applies.")
    user = (f"Today's date: {today.isoformat()}\n"
            f"{STORY_TYPE_NOTE[item['story_type']]}\n{mode_note}\n\n"
            f"LISTING BULLET:\n{item['text']}\n\n"
            f"FACTS:\n{facts_block}\n\n"
            "Write the article now.")
    markdown = llm.chat(system, user, model=model, temperature=0.3)
    markdown = re.sub(r"^```(?:markdown|md)?\s*|\s*```$", "", markdown.strip())
    return markdown


WEEKDAYS = {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"}


def unsupported_terms(sentence, support_text):
    """Numbers and capitalised names in a sentence that appear nowhere in the support text."""
    support = support_text.lower()
    missing = []
    for number in re.findall(r"\d+(?:[.,]\d+)*", sentence):
        number = number.rstrip(".,")
        if len(number) >= 2 and number not in support:
            missing.append(number)
    words = re.findall(r"[A-Za-z][A-Za-z'\u2019-]*", sentence)
    for index, word in enumerate(words):
        word = re.sub(r"['\u2019]s$", "", word)
        low = word.lower()
        if index == 0 or len(word) < 3 or not word[0].isupper() or low in WEEKDAYS or low in MONTHS:
            continue
        if low not in support and low.rstrip("s") not in support:
            missing.append(word)
    return missing


def verify_article(markdown, facts_block, model, extra_support=""):
    """Model flags suspicious sentences; code deletes one only if it can point to a missing name,
    number or quote. Flags it cannot confirm are kept and returned for human review."""
    system = "You are a strict fact-checker. Reply with JSON only."
    user = (f"FACTS:\n{facts_block}\n\nARTICLE:\n{markdown}\n\n"
            "List every sentence in the article that contains a name, number, date, place, quote "
            "or claim NOT supported by FACTS. Copy each sentence exactly as written. "
            "Return JSON like {\"unsupported\": [\"sentence\", ...]}. "
            "Return an empty list if everything is supported.")
    try:
        flagged = llm.chat_json(system, user, model=model).get("unsupported", [])
    except Exception:
        return markdown, [], []
    support = facts_block + "\n" + extra_support
    removed, review = [], []
    for sentence in flagged:
        sentence = sentence.strip() if isinstance(sentence, str) else ""
        if not sentence or sentence not in markdown:
            continue
        if unsupported_terms(sentence, support):
            markdown = markdown.replace(sentence, "")
            removed.append(sentence)
        else:
            review.append(sentence)
    markdown = re.sub(r"^\s*[-*]\s*$", "", markdown, flags=re.M)
    markdown = re.sub(r"^[ \t]+", "", markdown, flags=re.M)
    markdown = re.sub(r"\n{3,}", "\n\n", markdown)
    return markdown, removed, review


def strip_trailing_notes(markdown):
    """Remove self-commentary the model sometimes appends after the article."""
    head, sep, tail = markdown.rpartition("\n---\n")
    if sep and "\n# " in head and not re.search(r"^#", tail, re.M) and len(tail.split()) < 80:
        markdown = head.rstrip() + "\n"
    markdown = re.sub(r"\n+(?:This article|Note:|\*Note)[^\n]*(?:\n[^\n]+)*\s*$", "\n", markdown)
    return markdown


def remove_unsupported_literals(markdown, support_text, today):
    """Delete sentences with unsupported quotes or numbers, filler phrases, or future events told as past."""
    front = re.match(r"^---\n.*?\n---\n", markdown, re.S)
    front = front.group(0) if front else ""
    support = re.sub(r"\s+", " ", support_text.lower())
    removed = []

    def supported(sentence):
        low = sentence.lower()
        if FLUFF.search(low) or describes_future_as_past(sentence, today):
            return False
        if re.search(r'["\u201c]\s*["\u201d]', sentence):
            return False  # empty quote left behind by a bad generation
        for quote in re.findall(r'["\u201c]([^"\u201d]{4,})["\u201d]', low):
            if re.sub(r"\s+", " ", quote).strip(" .,") not in support:
                return False
        for number in re.findall(r"\d+(?:[.,]\d+)*", low):
            number = number.rstrip(".,")
            if len(number) >= 2 and number not in support:
                return False
        return True

    kept_lines = []
    for line in markdown[len(front):].split("\n"):
        if not line.strip() or line.lstrip().startswith(("#", "<!--")):
            kept_lines.append(line)
            continue
        prefix = re.match(r"^\s*(?:[-*]\s+)?", line).group(0)
        sentences = re.split(r"(?<=[.!?])\s+", line[len(prefix):])
        good = [x for x in sentences if supported(x)]
        removed += [x for x in sentences if x not in good]
        if good:
            kept_lines.append(prefix + " ".join(good))
    return front + "\n".join(kept_lines), removed


def drop_empty_sections(markdown):
    """Remove section headings whose section has no text left after cleaning."""
    lines = markdown.split("\n")
    out = []
    for i, line in enumerate(lines):
        if HEADING.match(line):
            body = []
            for nxt in lines[i + 1:]:
                if nxt.startswith("#"):
                    break
                body.append(nxt)
            if not [b for b in body if b.strip() and not b.strip().startswith("<!--")]:
                continue
        out.append(line)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out))


HEADING = re.compile(r"^#{2,6} ")


def normalize_headings(markdown):
    """Sections are always '##': the model sometimes mixes in '###' for some of them."""
    return re.sub(r"^#{3,6} ", "## ", markdown, flags=re.M)


def remove_duplicate_sentences(markdown):
    """Keep only the first copy of any sentence that appears more than once."""
    front = re.match(r"^---\n.*?\n---\n", markdown, re.S)
    front = front.group(0) if front else ""
    seen = set()
    removed = []
    out = []
    for line in markdown[len(front):].split("\n"):
        if not line.strip() or line.lstrip().startswith(("#", "<!--")):
            out.append(line)
            continue
        prefix = re.match(r"^\s*(?:[-*]\s+)?", line).group(0)
        kept = []
        for sentence in re.split(r"(?<=[.!?])\s+", line[len(prefix):]):
            key = re.sub(r"[^a-z0-9]+", " ", sentence.lower()).strip()
            if len(key) > 40 and key in seen:
                removed.append(sentence)
                continue
            seen.add(key)
            kept.append(sentence)
        if kept:
            out.append(prefix + " ".join(kept))
    return front + "\n".join(out), removed


def has_lede(markdown):
    """True if a text paragraph follows the headline (and dateline) before the first section."""
    body = re.sub(r"^---\n.*?\n---\n", "", markdown, count=1, flags=re.S)
    seen_h1 = False
    for line in (l.strip() for l in body.split("\n")):
        if not line:
            continue
        if line.startswith("# "):
            seen_h1 = True
            continue
        if not seen_h1 or DATELINE.match(line):
            continue
        return not line.startswith("#")
    return False


def ensure_lede(markdown, item, facts_block, support_text, today, model):
    """If cleaning removed the lede, write a short new one from the facts and insert it."""
    if has_lede(markdown):
        return markdown, False
    system = "You write the opening sentence or two of a news report. Use ONLY the FACTS."
    user = (f"Today's date: {today.isoformat()}\nLISTING BULLET:\n{item['text']}\n\nFACTS:\n{facts_block}\n\n"
            "Write a lede of one or two sentences (who, what, where, when). Plain text only, no heading. "
            "Match tense to the FACTS and never state something that is not in FACTS.")
    lede = llm.chat(system, user, model=model, temperature=0.2).strip()
    lede, _ = remove_unsupported_literals(lede, support_text, today)
    lede = lede.strip()
    section = re.search(r"\n#{2,6} ", markdown)
    if not lede or not section:
        return markdown, False
    at = section.start() + 1
    return markdown[:at] + lede + "\n\n" + markdown[at:], True


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:80]


def output_filename(markdown, headline, mode, today):
    match = re.search(r"^slug:\s*(\S+)", markdown, re.M)
    slug = slugify(match.group(1)) if match else slugify(headline)
    slug = re.sub(r"^\d{4}-\d{2}-\d{2}-?", "", slug)  # the model sometimes adds the date itself
    if mode == "ncr":
        city = re.search(r"^category:\s*ncr-([a-z]+)", markdown, re.M)
        return f"{today.isoformat()}-ncr-{city.group(1) if city else 'delhi'}-{slug}.md"
    return f"{today.isoformat()}-{slug}.md"


def run_item(item, skill_name, model, mode="national", out_dir=None, today=None):
    today = today or date.today()
    out_dir = Path(out_dir or OUTPUT_DIR)
    out_dir.mkdir(parents=True, exist_ok=True)
    skill_text = load_skill(skill_name)

    print(f"[{item['index']}] {item['headline']}")
    queries = plan_queries(item["text"], model, today)
    print(f"  queries: {queries}")
    sources = gather_sources(queries)
    sources.sort(key=lambda src: src.get("published", ""), reverse=True)
    print(f"  sources: {len(sources)}")

    fact_blocks = []
    for number, source in enumerate(sources, start=1):
        facts = extract_facts(item["text"], source, model)
        if facts:
            stamp = source["published"][:16].replace("T", " ") + " UTC" if source.get("published") else ""
            when = f" (published {stamp})" if stamp else ""
            fact_blocks.append(f"[S{number}] {source['title']}{when}\n{facts}")
    facts_block = "\n\n".join(fact_blocks)
    if not facts_block:
            return {"status": "done", "file": filename, "sources": len(sources),
            "removed": len(removed), "check_by_hand": len(review),
            "words": len(markdown.split()), "warnings": warnings,
            "removed_sentences": removed, "review_sentences": review,
            "queries": queries, "source_urls": [src["url"] for src in sources]}

    markdown = draft_article(skill_text, item, facts_block, mode, today, model)
    markdown = normalize_headings(strip_trailing_notes(markdown))
    markdown, removed, review = verify_article(markdown, facts_block, model, item["text"])
    markdown, literal_removed = remove_unsupported_literals(
        markdown, facts_block + "\n" + item["text"], today)
    removed += literal_removed
    markdown, duplicates = remove_duplicate_sentences(markdown)
    removed += duplicates
    markdown = drop_empty_sections(markdown)
    markdown, lede_added = ensure_lede(markdown, item, facts_block,
                                       facts_block + "\n" + item["text"], today, model)
    warnings = []
    if not has_lede(markdown):
        warnings.append("no lede")
    print(f"  verifier removed {len(removed)} sentence(s)")
    for sentence in removed:
        print(f"    removed: {sentence[:140]}")
    for sentence in review:
        print(f"    kept, check by hand: {sentence[:140]}")
    if lede_added:
        print("  lede was missing, wrote a new one from the facts")
    for warning in warnings:
        print(f"  WARNING: {warning}")

    filename = output_filename(markdown, item["headline"], mode, today)
    (out_dir / filename).write_text(markdown, encoding="utf-8")
    debug = out_dir / "debug"
    debug.mkdir(exist_ok=True)
    (debug / f"{filename}.facts.txt").write_text(
        f"QUERIES: {queries}\n\nSOURCES:\n" +
        "\n".join(f"- {s['url']}" for s in sources) +
        f"\n\nFACTS:\n{facts_block}\n\nREMOVED BY VERIFIER:\n" + "\n".join(removed) +
        "\n\nFLAGGED BY MODEL BUT KEPT (check by hand):\n" + "\n".join(review),
        encoding="utf-8")
    return {"status": "done", "file": filename, "sources": len(sources),
            "removed": len(removed), "check_by_hand": len(review),
            "words": len(markdown.split()), "warnings": warnings}