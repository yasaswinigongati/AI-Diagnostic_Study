"""Central configuration. Everything tunable lives here or in .env."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

# STORAGE_DIR can be overridden (the test-suite points it at a temp folder).
STORAGE = Path(os.getenv("STORAGE_DIR", ROOT / "storage"))
UPLOAD_DIR = STORAGE / "uploads"
CHROMA_DIR = STORAGE / "chroma_db"
DB_PATH = STORAGE / "study_app.db"
SAMPLE_DIR = ROOT / "sample_data"
FRONTEND_DIST = ROOT / "frontend" / "dist"

for _d in (STORAGE, UPLOAD_DIR, CHROMA_DIR):
    _d.mkdir(parents=True, exist_ok=True)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
GEMINI_EMBED_MODEL = os.getenv("GEMINI_EMBED_MODEL", "gemini-embedding-001")

# Generation: real LLM when a key exists, deterministic offline engine otherwise.
USE_LLM = bool(GEMINI_API_KEY) and os.getenv("FORCE_OFFLINE", "0") != "1"

_embed_pref = os.getenv("EMBED_PROVIDER", "auto").lower()
if _embed_pref == "gemini" or (_embed_pref == "auto" and USE_LLM):
    EMBED_PROVIDER = "gemini" if GEMINI_API_KEY else "local"
else:
    EMBED_PROVIDER = "local"

# Retrieval: ignore chunks scoring below this cosine similarity.
# Tuned per embedding family because their score ranges differ a lot.
MIN_SIMILARITY = float(
    os.getenv("MIN_SIMILARITY", "0.45" if EMBED_PROVIDER == "gemini" else "0.05")
)

DEMO_EMAIL = "student@demo.com"
DEMO_PASSWORD = "demo123"
DEMO_NAME = "Demo Student"

DOC_TYPES = ["Syllabus", "Study Material", "Past Papers"]

# Quiz bands from the brief
WEAK_BELOW = 0.50
STRONG_AT = 0.80
