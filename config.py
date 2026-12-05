import os
from pathlib import Path

BASE_DIR = Path(__file__).parent
SKILLS_DIR = BASE_DIR / "skills"
OUTPUT_DIR = BASE_DIR / "output"

# Ollama runs on the same VM, so localhost is fine for Phase 1
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
DEFAULT_MODEL = os.getenv("MODEL", "qwen2.5:7b-instruct-q4_K_M")

# Ollama's default context is small and silently truncates long prompts.
# The SKILL.md plus fetched facts needs far more than the default.
NUM_CTX = int(os.getenv("NUM_CTX", "16384"))

# Own news index (SQLite) filled from RSS feeds
DB_PATH = Path(os.getenv("NEWS_DB", BASE_DIR / "news.db"))
FEEDS_FILE = BASE_DIR / "feeds.json"
KEEP_DAYS = 30          # articles older than this are pruned on ingest
SEARCH_DAYS = 7         # only search articles published in the last N days
MIN_LOCAL_RESULTS = 3   # below this, widen with Google News RSS

QUERIES_PER_STORY = 3
RESULTS_PER_QUERY = 5
MAX_SOURCES = 5
MAX_SOURCE_CHARS = 5000
