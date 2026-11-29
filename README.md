# GapFinder AI

A study app that tests you before you ask anything. You upload your syllabus, notes and past papers; it quizzes you from your own material, shows which topics are weak, and plans your revision around them.

Upload → quiz → gap report → plan → retake → plan updates itself.

## Run it

```bash
./run.sh
```

Open http://localhost:8000 and log in with `student@demo.com` / `demo123`. The demo account already has a Biology course and two quiz attempts, so every page has data. Take a third quiz and watch the plan change.

Needs Python 3.10+ and Node 18+. Tests: `pytest tests`.

## Deploy to Render

The repository includes [render.yaml](render.yaml) for a one-click Blueprint deployment.

1. Push the repository to GitHub.
2. In Render, choose **New > Blueprint** and connect this repository.
3. Render will build the React frontend and start FastAPI.
4. The configured 1 GB disk is mounted at `/var/data` for SQLite, uploads and ChromaDB.
5. Open the public Render URL and log in with:

```text
student@demo.com
demo123
```

For a manual web-service deployment, use:

```text
Build Command:
pip install -r requirements.txt && npm --prefix frontend install --no-audit --no-fund && npm --prefix frontend run build

Start Command:
python -m backend.seed_demo && python -m uvicorn backend.main:app --host 0.0.0.0 --port $PORT
```

Set these environment variables:

```text
PYTHON_VERSION=3.11.9
FORCE_OFFLINE=1
EMBED_PROVIDER=local
STORAGE_DIR=/var/data
```

Attach a persistent disk mounted at `/var/data`, with at least 1 GB of storage.

## How it works

**Retrieval and generation are separate.** Your files are split into chunks (with file, page and section) and stored in ChromaDB, one collection per user. To write a question or an answer, the app first searches for the 3 to 5 closest chunks of your notes, then gives only those to the model. Citations come from the chunk's saved label, not from the model, so it can't invent a page. If nothing relevant is found, the tutor says your material doesn't cover it.

**Gap report.** Below 50% accuracy is weak, 50–79% medium, 80%+ strong. Each topic gets a written reason built from the questions you missed.

**Priority** = `(1 - accuracy) × (1 + 0.2 × past-paper questions on that topic)`. Weak, exam-heavy topics come first.

**Plan.** Priority becomes minutes, spread over your days. Big topics get a study block plus a practice block a couple of days later, using that topic's past-paper questions. Mastered topics drop out, and the last day is a retake. Submitting a quiz rebuilds the plan and lists what changed.

## AI or no AI

With no API key it runs fully offline (local embeddings, simple fill-in-the-term questions). Put a `GEMINI_API_KEY` in `.env` and Gemini writes the questions, grading, reasons and tutor answers instead. Retrieval and citations work the same either way. I only tested the offline mode.

## Layout

`backend/` FastAPI, SQLite, ChromaDB, the quiz and plan logic · `frontend/` React + Tailwind · `sample_data/` the demo course · `tests/` API tests

## Limits

- Scanned PDFs aren't supported (no OCR).
- Login is a plain demo token, not production auth.
- No teacher view yet.
