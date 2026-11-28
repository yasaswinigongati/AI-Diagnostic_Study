## AI-Study
A study app that finds what you don't know. Upload your syllabus, notes and past papers, take a quiz made from your own notes, and get a gap report and a revision plan that updates as you improve.

Run
bash
./run.sh

Open http://localhost:8000 and log in with student@demo.com / demo123. The demo account has a sample Biology course and two attempts already done.

How it works
Notes are split into chunks tagged with file and page, and stored in ChromaDB.
Every quiz question and tutor answer first retrieves the closest chunks, then writes only from those. Citations come from the chunk's label, not the model.
Topics are Weak (under 50%), Medium (50–79%) or Strong (80%+).
Priority = (1 - accuracy) × (1 + 0.2 × past-paper questions). The plan schedules the highest priority first and rebuilds after every quiz.
AI

Runs offline by default. Add GEMINI_API_KEY to .env to use Gemini (untested).

Stack: FastAPI, SQLite, ChromaDB, React, Tailwind

cd frontend
npm run dev

python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
