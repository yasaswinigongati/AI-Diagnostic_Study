import os
import tempfile

# Must run before the backend is imported: isolated storage + deterministic offline engine.
os.environ["STORAGE_DIR"] = tempfile.mkdtemp(prefix="gapfinder-test-")
os.environ["FORCE_OFFLINE"] = "1"
os.environ["GEMINI_API_KEY"] = ""
