import re

SECTION_PATTERNS = {
    "day_ahead": re.compile(r"day\s+ahead", re.I),
    "follow_up": re.compile(r"follow[\s-]*up", re.I),
}
BULLET = re.compile(r"^\s*(?:[-*\u2022]|\d+[.)])\s+(.*\S)")


def _section_of(line):
    # Section headers are short lines like "DAY AHEAD" or "## FOLLOW UP STORIES"
    if len(line) > 60:
        return None
    for name, pattern in SECTION_PATTERNS.items():
        if pattern.search(line):
            return name
    return None


def _headline(text):
    first = re.split(r"\s+[\u2014\u2013-]\s+|\.\s+", text, maxsplit=1)[0]
    return first[:140].strip()


def parse_listing(text):
    """Split a DAY AHEAD / FOLLOW UP listing into one item per bullet."""
    items = []
    section = "follow_up"
    current = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        bullet = BULLET.match(raw)
        if bullet:
            if current:
                items.append(current)
            current = {"story_type": section, "text": bullet.group(1).strip()}
            continue
        header = _section_of(line)
        if header:
            if current:
                items.append(current)
                current = None
            section = header
            continue
        if current:
            current["text"] += " " + line
    if current:
        items.append(current)
    for index, item in enumerate(items, start=1):
        item["index"] = index
        item["headline"] = _headline(item["text"])
    return items
