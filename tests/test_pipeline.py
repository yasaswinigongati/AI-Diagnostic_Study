"""End-to-end test of the whole loop over the real HTTP API:
Upload -> topic map -> grounded quiz -> grade -> gap report -> plan -> re-test -> plan adapts -> grounded tutor."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.diagnostic import classify_topic_gap
from backend.main import app

SAMPLES = Path(__file__).resolve().parent.parent / "sample_data"
FILES = [
    ("Biology_Syllabus.txt", "Syllabus"),
    ("Biology_Notes_Cell_and_Energy.pdf", "Study Material"),
    ("Biology_Notes_Genetics.txt", "Study Material"),
    ("Biology_Past_Paper_2024.pdf", "Past Papers"),
    ("Biology_Past_Paper_2023.txt", "Past Papers"),
]


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def register(client, email):
    r = client.post("/api/auth/register", json={"email": email, "password": "secret1", "name": "Tester"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture(scope="module")
def student(client):
    h = register(client, "loop@test.com")
    for name, kind in FILES:
        with open(SAMPLES / name, "rb") as f:
            r = client.post("/api/documents", headers=h, files={"file": (name, f)}, data={"doc_type": kind})
        assert r.status_code == 200, r.text
    return h


def answer_all(client, h, quiz, correct: bool):
    """Submit every question right (using the stored key) or every question wrong."""
    from backend.database import QuizQuestion, SessionLocal

    with SessionLocal() as db:
        keys = {q.id: q for q in db.query(QuizQuestion).filter(QuizQuestion.attempt_id == quiz["id"])}
    answers = {}
    for q in quiz["questions"]:
        k = keys[q["id"]]
        if correct:
            answers[str(q["id"])] = k.correct_answer
        else:
            answers[str(q["id"])] = next((o for o in k.options if o != k.correct_answer), "no idea")
    return client.post(f"/api/quiz/{quiz['id']}/submit", headers=h, json={"answers": answers}).json()


# ---------------------------------------------------------------- auth
def test_demo_login_and_bad_password(client):
    ok = client.post("/api/auth/login", json={"email": "student@demo.com", "password": "demo123"})
    assert ok.status_code == 200 and ok.json()["token"]
    assert client.post("/api/auth/login", json={"email": "student@demo.com", "password": "nope"}).status_code == 401
    assert client.get("/api/documents").status_code == 401


# ---------------------------------------------------------------- pure maths from the brief
@pytest.mark.parametrize("correct,total,status", [(1, 4, "Weak"), (2, 4, "Medium"), (3, 4, "Medium"), (4, 5, "Strong"), (0, 0, "Weak")])
def test_gap_thresholds(correct, total, status):
    assert classify_topic_gap(correct, total, 3)["status"] == status


def test_priority_formula():
    # (1 - accuracy) * (1 + 0.2 * frequency)
    assert classify_topic_gap(0, 4, 5)["priority_score"] == 2.0
    assert classify_topic_gap(4, 4, 5)["priority_score"] == 0.0


# ---------------------------------------------------------------- ingestion + topic map
def test_documents_chunked_with_metadata(client, student):
    docs = client.get("/api/documents", headers=student).json()
    assert {d["doc_type"] for d in docs} == {"Syllabus", "Study Material", "Past Papers"}
    assert all(d["chunks"] > 0 for d in docs)
    pdf = next(d for d in docs if d["filename"].endswith("Energy.pdf"))
    assert pdf["pages"] == 8


def test_topic_map_and_weightage(client, student):
    tm = client.get("/api/topics", headers=student).json()
    names = [t["name"] for t in tm["topics"]]
    assert names[:2] == ["Cell Structure and Organelles", "Photosynthesis"] and len(names) == 6
    assert all(len(t["subtopics"]) >= 4 for t in tm["topics"])
    assert tm["total_past_questions"] == 20 and tm["mapped_questions"] >= 18
    photo = next(t for t in tm["topics"] if t["name"] == "Photosynthesis")
    assert photo["past_paper_frequency"] >= 3
    assert abs(sum(t["weightage_pct"] for t in tm["topics"]) - 100) < 1


# ---------------------------------------------------------------- grounded quiz
def test_quiz_is_grounded_cited_and_hides_answers(client, student):
    quiz = client.post("/api/quiz/generate", headers=student, json={"per_topic": 3}).json()
    assert quiz["total"] == len(quiz["questions"]) == 18
    study = {d["filename"] for d in client.get("/api/documents", headers=student).json() if d["doc_type"] == "Study Material"}
    for q in quiz["questions"]:
        fname, page = q["citation"].rsplit(", Page ", 1)
        assert fname in study and int(page) >= 1          # cites a real study file, never the syllabus or past papers
        assert "correct_answer" not in q and "explanation" not in q  # no answer leakage before submission
        if q["qtype"] == "mcq":
            assert len(q["options"]) == 4 and len(set(o.lower() for o in q["options"])) == 4


def test_every_answer_exists_verbatim_in_cited_source(client, student):
    from backend.database import QuizQuestion, SessionLocal

    quiz = client.post("/api/quiz/generate", headers=student, json={"per_topic": 2, "topic_ids": None}).json()
    with SessionLocal() as db:
        for q in db.query(QuizQuestion).filter(QuizQuestion.attempt_id == quiz["id"]):
            assert q.correct_answer.lower() in q.source_text.lower(), (q.question, q.correct_answer)


# ---------------------------------------------------------------- the full diagnose -> plan -> re-test loop
def test_full_loop_plan_adapts(client, student):
    # 1) fail everything -> everything Weak, each with a written diagnosis
    q1 = client.post("/api/quiz/generate", headers=student, json={"per_topic": 3}).json()
    r1 = answer_all(client, student, q1, correct=False)
    assert r1["score_pct"] == 0.0
    gap1 = client.get("/api/gap-report", headers=student).json()
    assert gap1["counts"]["Weak"] == 6
    assert all(t["reason"] and t["review_sources"] for t in gap1["topics"])
    assert gap1["topics"][0]["priority_score"] >= gap1["topics"][-1]["priority_score"]  # worst-first

    # 2) build a 5 day x 2 h plan
    plan1 = client.post("/api/plan", headers=student, json={"days": 5, "hours_per_day": 2}).json()
    assert plan1["totals"]["planned_minutes"] <= 600
    assert all(d["total_minutes"] <= 120 for d in plan1["days"])
    studied1 = {s["topic_id"] for d in plan1["days"] for s in d["sessions"] if s["kind"] == "study"}
    assert len(studied1) >= 5

    # 3) re-test and ace it -> plan must shrink by itself
    q2 = client.post("/api/quiz/generate", headers=student, json={"per_topic": 3}).json()
    r2 = answer_all(client, student, q2, correct=True)
    assert r2["score_pct"] == 100.0 and r2["plan_changes"], "plan should auto-update after a submit"
    gap2 = client.get("/api/gap-report", headers=student).json()
    assert gap2["counts"]["Strong"] == 6 and gap2["readiness_pct"] == 100.0
    plan2 = client.get("/api/plan", headers=student).json()
    assert plan2["version"] == 2 and plan2["totals"]["planned_minutes"] < plan1["totals"]["planned_minutes"]
    assert not [s for d in plan2["days"] for s in d["sessions"] if s["kind"] == "study"], "mastered topics are removed"
    assert len(plan2["mastered"]) == 6 and any("removed" in c for c in plan2["changes"])

    # 4) progress dashboard shows the climb
    prog = client.get("/api/progress", headers=student).json()
    assert [a["score_pct"] for a in prog["attempts"]][-2:] == [0.0, 100.0] and prog["overall_delta"] > 0


def test_feedback_explains_and_cites(client, student):
    q = client.post("/api/quiz/generate", headers=student, json={"per_topic": 2}).json()
    r = answer_all(client, student, q, correct=False)
    for item in r["questions"]:
        assert not item["is_correct"] and item["citation"] in item["feedback"] and item["correct_answer"] in item["feedback"]


# ---------------------------------------------------------------- tutor: grounded or silent
def test_tutor_answers_from_notes_and_refuses_otherwise(client, student):
    ok = client.post("/api/chat", headers=student, json={"message": "What is the role of RuBisCO?"}).json()
    assert ok["covered"] and "RuBisCO" in ok["answer"]
    assert ok["sources"] and ok["sources"][0]["citation"] == "Biology_Notes_Cell_and_Energy.pdf, Page 3"  # verified against the PDF: RuBisCO is on p.3
    off = client.post("/api/chat", headers=student, json={"message": "Who won the 1998 football world cup?"}).json()
    assert off["covered"] is False and off["sources"] == [] and "does not cover" in off["answer"]


# ---------------------------------------------------------------- isolation
def test_users_cannot_see_each_others_data(client, student):
    other = register(client, "other@test.com")
    assert client.get("/api/documents", headers=other).json() == []
    assert client.get("/api/gap-report", headers=other).json()["topics"] == []
    attempts = client.get("/api/quiz", headers=student).json()
    assert client.get(f"/api/quiz/{attempts[0]['id']}", headers=other).status_code == 404
    chat = client.post("/api/chat", headers=other, json={"message": "What is the role of RuBisCO?"}).json()
    assert chat["covered"] is False  # other user has no material, so nothing leaks from the first student's files


def test_rejects_bad_uploads(client, student):
    r = client.post("/api/documents", headers=student, files={"file": ("x.exe", b"MZ")}, data={"doc_type": "Study Material"})
    assert r.status_code == 400
    r = client.post("/api/documents", headers=student, files={"file": ("x.txt", b"hello world")}, data={"doc_type": "Homework"})
    assert r.status_code == 400
