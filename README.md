# GapFinder AI

An AI-assisted study app that uses your syllabus, notes, and past papers to generate quizzes, identify weak topics, and create revision plans.

## Run locally (Windows)

Requires Python 3.10+ and Node.js 18+.

### One-time setup

Run from the project folder:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
python -m backend.seed_demo
cd frontend
npm install
cd ..
```

Run `python -m backend.seed_demo` only once; it resets the demo account's study data. Demo login: `student@demo.com` / `demo123`.

### Start the app

Open two PowerShell terminals in the project folder.

**Terminal 1 — backend:**

```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

**Terminal 2 — frontend:**

```powershell
cd frontend
npm run dev
```

Open the URL Vite prints, usually http://localhost:5173.

## Deploy the backend to Vercel

The Vercel project should use the repository root as its Root Directory. The
`pyproject.toml` configuration points Vercel to the FastAPI application at
`backend.main:app`.
