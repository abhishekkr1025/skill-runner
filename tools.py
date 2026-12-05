import urllib.parse
import xml.etree.ElementTree as ET

import requests
import trafilatura

import news_index
from config import MAX_SOURCE_CHARS, MIN_LOCAL_RESULTS, RESULTS_PER_QUERY

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; HallabolSkillRunner/0.1)"}


def _search_gnews(query):
    # NOTE: Google News RSS links are redirect URLs and often do not resolve to
    # the publisher page with a plain GET. If Hallabol's existing news pipeline
    # already resolves them, reuse that code here.
    url = ("https://news.google.com/rss/search?q=" + urllib.parse.quote(query + " when:7d")
           + "&hl=en-IN&gl=IN&ceid=IN:en")
    response = requests.get(url, headers=HEADERS, timeout=30)
    response.raise_for_status()
    root = ET.fromstring(response.content)
    results = []
    for item in root.iter("item"):
        results.append({"title": item.findtext("title", ""),
                        "url": item.findtext("link", ""),
                        "snippet": item.findtext("description", "")})
        if len(results) >= RESULTS_PER_QUERY:
            break
    return results


def web_search(query):
    """Own news index first, Google News RSS only to fill gaps."""
    results = []
    try:
        results = news_index.search(query)
    except Exception as exc:
        print(f"  local index search failed: {exc}")
    if len(results) < MIN_LOCAL_RESULTS:
        try:
            results += _search_gnews(query)
        except Exception as exc:
            print(f"  gnews search failed: {exc}")
    return results


def web_fetch(url):
    """Return readable article text, truncated. Empty string on failure."""
    try:
        response = requests.get(url, headers=HEADERS, timeout=30)
        response.raise_for_status()
        text = trafilatura.extract(response.text) or ""
    except Exception:
        return ""
    return text[:MAX_SOURCE_CHARS]
