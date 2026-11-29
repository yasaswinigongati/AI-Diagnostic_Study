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

## Hosted demo

The frontend is hosted on [Vercel](https://frontend-rho-rose-71.vercel.app/) and the API is hosted on [Render](https://ai-diagnostic-study.onrender.com).

Configure these environment variables, then redeploy both services:

- **Vercel:** `VITE_API_BASE_URL=https://ai-diagnostic-study.onrender.com`
- **Render:** `FRONTEND_ORIGINS=https://frontend-rho-rose-71.vercel.app`

Attach a persistent Render disk mounted at `/var/data` and set `STORAGE_DIR=/var/data` so demo data survives restarts. After the disk is mounted, run `python -m backend.seed_demo` once in the Render Shell to create and populate the demo account.

Check `https://ai-diagnostic-study.onrender.com/api/health` to verify the API. The Render root URL may return 404 when only the backend is deployed; that is expected.

https://ai-diagnostic-study.onrender.com