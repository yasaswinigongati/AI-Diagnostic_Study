"""FastAPI entry point.  Run:  uvicorn backend.main:app --reload --port 8000"""
from __future__ import annotations

import os
import secrets
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import diagnostic as dx
from . import rag_engine as rag
from .config import DEMO_EMAIL, DEMO_PASSWORD, DOC_TYPES, FRONTEND_DIST, USE_LLM
from .database import AuthToken, Document, QuizAttempt, User, create_user, get_db, init_db, verify_password
from .models import ChatIn, LoginIn, PlanIn, QuizGenerateIn, RegisterIn, SubmitIn

MAX_UPLOAD_MB = 15


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="GapFinder AI", version="1.0.0", lifespan=lifespan)
frontend_origins = [origin.strip() for origin in os.getenv("FRONTEND_ORIGINS", "").split(",") if origin.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", *frontend_origins],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ------------------------------------------------------------------ auth
def current_user(authorization: str = Header(default=""), db: Session = Depends(get_db)) -> User:
    token = authorization.removeprefix("Bearer ").strip()
    row = db.get(AuthToken, token) if token else None
    user = db.get(User, row.user_id) if row else None
    if not user:
        raise HTTPException(401, "Please log in again.")
    return user


def _session(db: Session, user: User) -> dict:
    token = secrets.token_urlsafe(32)
    db.add(AuthToken(token=token, user_id=user.id))
    db.commit()
    return {"token": token, "user": {"id": user.id, "email": user.email, "name": user.name}}


@app.post("/api/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower().strip()))
    if not user or not verify_password(user, body.password):
        raise HTTPException(401, "Wrong email or password.")
    return _session(db, user)


@app.post("/api/auth/register")
def register(body: RegisterIn, db: Session = Depends(get_db)):
    if "@" not in body.email:
        raise HTTPException(400, "Enter a valid email.")
    if db.scalar(select(User).where(User.email == body.email.lower().strip())):
        raise HTTPException(409, "That email is already registered.")
    return _session(db, create_user(db, body.email, body.password, body.name.strip() or "Student"))


@app.get("/api/auth/me")
def me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return {"user": {"id": user.id, "email": user.email, "name": user.name}, "state": dx.user_state(db, user)}


@app.get("/api/health")
def health():
    return {"ok": True, "engine": rag.engine_name(), "llm": USE_LLM, "demo": {"email": DEMO_EMAIL, "password": DEMO_PASSWORD}}


# ------------------------------------------------------------------ documents
@app.post("/api/documents")
async def upload_document(
    file: UploadFile = File(...), doc_type: str = Form(...), user: User = Depends(current_user), db: Session = Depends(get_db)
):
    if doc_type not in DOC_TYPES:
        raise HTTPException(400, f"doc_type must be one of {DOC_TYPES}")
    name = Path(file.filename or "upload").name
    suffix = Path(name).suffix.lower()
    if suffix not in (".pdf", ".txt", ".md"):
        raise HTTPException(400, "Only PDF, TXT or MD files are supported.")
    data = await file.read()
    if len(data) > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"File is larger than {MAX_UPLOAD_MB} MB.")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / f"upload{suffix}"
        path.write_bytes(data)
        try:
            doc = dx.ingest_document(db, user, path, name, doc_type)
        except ValueError as e:
            raise HTTPException(422, str(e))
        except Exception as e:  # corrupt PDF etc.
            raise HTTPException(422, f"Could not read this file: {e!s:.150}")
    topic_summary = dx.build_topic_map(db, user) if doc_type in ("Syllabus", "Past Papers") else None
    return {"document": {"id": doc.id, "filename": doc.filename, "doc_type": doc.doc_type, "pages": doc.n_pages, "chunks": doc.n_chunks}, "topic_map": topic_summary}


@app.get("/api/documents")
def documents(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return dx.list_documents(db, user)


@app.delete("/api/documents/{doc_id}")
def remove_document(doc_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    doc = db.get(Document, doc_id)
    if not doc or doc.user_id != user.id:
        raise HTTPException(404, "Document not found.")
    dx.delete_document(db, user, doc)
    return {"ok": True}


# ------------------------------------------------------------------ topic map
@app.get("/api/topics")
def topics(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return dx.topic_map(db, user)


@app.post("/api/topics/build")
def rebuild_topics(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return dx.build_topic_map(db, user)


# ------------------------------------------------------------------ quiz
@app.post("/api/quiz/generate")
def quiz_generate(body: QuizGenerateIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    try:
        return dx.generate_quiz(db, user, body.topic_ids, body.per_topic, body.weak_only)
    except ValueError as e:
        raise HTTPException(400, str(e))


def _own_attempt(db: Session, user: User, attempt_id: int) -> QuizAttempt:
    a = db.get(QuizAttempt, attempt_id)
    if not a or a.user_id != user.id:
        raise HTTPException(404, "Quiz not found.")
    return a


@app.get("/api/quiz/{attempt_id}")
def quiz_get(attempt_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    a = _own_attempt(db, user, attempt_id)
    return dx.serialize_attempt(db, a, reveal=a.status == "submitted")


@app.post("/api/quiz/{attempt_id}/submit")
def quiz_submit(attempt_id: int, body: SubmitIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    a = _own_attempt(db, user, attempt_id)
    try:
        return dx.submit_attempt(db, user, a, body.answers)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/quiz")
def attempts(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return dx.list_attempts(db, user)


# ------------------------------------------------------------------ diagnosis, plan, progress, chat
@app.get("/api/gap-report")
def gap_report(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return dx.gap_report(db, user)


@app.post("/api/plan")
def plan_create(body: PlanIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    try:
        return dx.build_plan(db, user, body.days, body.hours_per_day)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/plan")
def plan_get(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return dx.get_plan(db, user)


@app.get("/api/progress")
def progress(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return dx.progress(db, user)


@app.post("/api/chat")
def chat(body: ChatIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return dx.tutor_chat(db, user, body.message, body.topic_id)


@app.post("/api/demo/load")
def load_demo(with_history: bool = True, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Replace this account's data with the bundled Biology course (optionally with two past attempts)."""
    return dx.load_sample_course(db, user, with_history)


# ------------------------------------------------------------------ serve the built React app
if FRONTEND_DIST.exists():
    from fastapi.staticfiles import StaticFiles

    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{path:path}")
    def spa(path: str):
        target = (FRONTEND_DIST / path).resolve()
        if path and FRONTEND_DIST.resolve() in target.parents and target.is_file():
            return FileResponse(target)
        return FileResponse(FRONTEND_DIST / "index.html")
