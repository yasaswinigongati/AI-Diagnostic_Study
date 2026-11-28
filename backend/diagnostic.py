"""The study-doctor logic: topic map, quiz, grading, gap report, adaptive plan, tutor, progress.

This module is the only place that talks to both SQLite and the RAG engine. The RAG engine itself never
touches the database, which keeps retrieval/generation testable and separate.
"""
from __future__ import annotations

import re
import shutil
import uuid
from collections import defaultdict
from datetime import timedelta
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from . import rag_engine as rag
from .config import MIN_SIMILARITY, SAMPLE_DIR, STRONG_AT, UPLOAD_DIR, WEAK_BELOW
from .database import (
    AttemptAnswer,
    Chunk,
    Document,
    PastQuestion,
    QuizAttempt,
    QuizQuestion,
    RevisionPlan,
    Topic,
    TopicResult,
    User,
    iso,
    utcnow,
)
from .ingestion import extract_chunks_with_metadata


# ============================================================================ classification
def classify_topic_gap(correct: int, total: int, exam_frequency: int) -> dict:
    """Weak < 50% <= Medium < 80% <= Strong. priority = (1 - accuracy) * (1 + 0.2 * past-paper frequency)."""
    accuracy = (correct / total) if total > 0 else 0.0
    if accuracy < WEAK_BELOW:
        status, color = "Weak", "red"
    elif accuracy < STRONG_AT:
        status, color = "Medium", "yellow"
    else:
        status, color = "Strong", "green"
    return {
        "accuracy_pct": round(accuracy * 100, 1),
        "status": status,
        "badge_color": color,
        "priority_score": priority_score(accuracy, exam_frequency),
    }


def priority_score(accuracy: float, exam_frequency: int) -> float:
    return round((1.0 - accuracy) * (1 + exam_frequency * 0.2), 2)


# ============================================================================ documents
def _safe_name(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._ -]", "_", Path(name).name)[:120] or "file"


def ingest_document(db: Session, user: User, src: Path, filename: str, doc_type: str) -> Document:
    """Parse -> chunk -> embed -> store. A re-upload of the same filename+type replaces the old copy."""
    old = db.scalar(select(Document).where(Document.user_id == user.id, Document.filename == filename, Document.doc_type == doc_type))
    if old:
        _remove_document_rows(db, user, old)

    chunks, n_pages, raw = extract_chunks_with_metadata(src, filename, doc_type)
    if not chunks:
        raise ValueError("No readable text found. Scanned/image-only PDFs are not supported (no OCR).")

    dest_dir = UPLOAD_DIR / str(user.id)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"{uuid.uuid4().hex[:8]}_{_safe_name(filename)}"
    if src.resolve() != dest.resolve():
        shutil.copyfile(src, dest)

    doc = Document(user_id=user.id, filename=filename, doc_type=doc_type, stored_path=str(dest), n_pages=n_pages, n_chunks=len(chunks), raw_text=raw)
    db.add(doc)
    db.flush()
    ids = rag.index_chunks(user.id, doc.id, chunks)
    for cid, c in zip(ids, chunks):
        m = c["metadata"]
        db.add(Chunk(id=cid, user_id=user.id, document_id=doc.id, text=c["text"], filename=filename, doc_type=doc_type, page=m["page"], section=m["section"], idx=m["idx"]))
    db.commit()
    return doc


def _remove_document_rows(db: Session, user: User, doc: Document) -> None:
    rag.delete_document(user.id, doc.id)
    db.execute(delete(Chunk).where(Chunk.document_id == doc.id))
    db.execute(delete(PastQuestion).where(PastQuestion.document_id == doc.id))
    Path(doc.stored_path).unlink(missing_ok=True)
    db.delete(doc)
    db.commit()


def delete_document(db: Session, user: User, doc: Document) -> None:
    doc_type = doc.doc_type
    _remove_document_rows(db, user, doc)
    if doc_type in ("Syllabus", "Past Papers"):
        build_topic_map(db, user)


def list_documents(db: Session, user: User) -> list[dict]:
    docs = db.scalars(select(Document).where(Document.user_id == user.id).order_by(Document.created_at)).all()
    return [{"id": d.id, "filename": d.filename, "doc_type": d.doc_type, "pages": d.n_pages, "chunks": d.n_chunks, "uploaded_at": iso(d.created_at)} for d in docs]


# ============================================================================ topic map & weightage
def build_topic_map(db: Session, user: User) -> dict:
    """Syllabus -> topic tree (stored as Topic rows). Past papers -> questions -> nearest topic by embeddings
    -> past_paper_frequency and weightage. Safe to re-run: topics are matched by name so quiz history survives."""
    syllabus_docs = db.scalars(select(Document).where(Document.user_id == user.id, Document.doc_type == "Syllabus")).all()
    existing = {(t.parent_id, t.name.lower()): t for t in db.scalars(select(Topic).where(Topic.user_id == user.id)).all()}
    seen: set[int] = set()

    if syllabus_docs:
        tree = rag.generate_topic_tree("\n\n".join(d.raw_text for d in syllabus_docs))
        for pos, node in enumerate(tree.topics):
            top = existing.get((None, node.name.lower()))
            if not top:
                top = Topic(user_id=user.id, name=node.name, parent_id=None)
                db.add(top)
                db.flush()
            top.position, top.active = pos, True
            seen.add(top.id)
            for spos, sub in enumerate(node.subtopics):
                st = existing.get((top.id, sub.lower()))
                if not st:
                    st = Topic(user_id=user.id, name=sub, parent_id=top.id)
                    db.add(st)
                    db.flush()
                st.position, st.active = spos, True
                seen.add(st.id)
    for t in existing.values():
        if t.id not in seen:
            t.active = False
    db.commit()

    return _map_past_papers(db, user)


def _active_topics(db: Session, user_id: int) -> tuple[list[Topic], dict[int, list[Topic]]]:
    rows = db.scalars(select(Topic).where(Topic.user_id == user_id, Topic.active.is_(True)).order_by(Topic.position)).all()
    tops = [t for t in rows if t.parent_id is None]
    subs: dict[int, list[Topic]] = defaultdict(list)
    for t in rows:
        if t.parent_id is not None:
            subs[t.parent_id].append(t)
    return tops, subs


def _map_past_papers(db: Session, user: User) -> dict:
    tops, subs = _active_topics(db, user.id)
    db.execute(delete(PastQuestion).where(PastQuestion.user_id == user.id))
    for t in tops:
        t.past_paper_frequency, t.weightage = 0, 0.0

    papers = db.scalars(select(Document).where(Document.user_id == user.id, Document.doc_type == "Past Papers")).all()
    questions: list[tuple[int, str]] = []
    for p in papers:
        questions += [(p.id, q) for q in rag.generate_past_questions(p.raw_text)]

    mapped = 0
    if tops and questions:
        entries: list[tuple[int, str]] = []
        for t in tops:
            names = [s.name for s in subs[t.id]]
            entries.append((t.id, t.name))
            entries.append((t.id, f"{t.name}. {' '.join(names)}"))
            entries += [(t.id, f"{t.name} {n}") for n in names]
        floor = MIN_SIMILARITY * 0.5
        matches = rag.match_questions_to_topics(entries, [q for _, q in questions])
        counts: dict[int, int] = defaultdict(int)
        for (doc_id, q), (tid, sim) in zip(questions, matches):
            ok = tid is not None and sim >= floor
            db.add(PastQuestion(user_id=user.id, document_id=doc_id, text=q, topic_id=tid if ok else None, similarity=sim))
            if ok:
                counts[tid] += 1
                mapped += 1
        for t in tops:
            t.past_paper_frequency = counts.get(t.id, 0)
            t.weightage = round(counts.get(t.id, 0) / mapped, 4) if mapped else 0.0
    else:
        for doc_id, q in questions:
            db.add(PastQuestion(user_id=user.id, document_id=doc_id, text=q, topic_id=None, similarity=0.0))
    db.commit()
    return {"topics": len(tops), "past_questions": len(questions), "mapped_questions": mapped, "engine": rag.engine_name()}


def topic_map(db: Session, user: User) -> dict:
    tops, subs = _active_topics(db, user.id)
    pqs = db.scalars(select(PastQuestion).where(PastQuestion.user_id == user.id)).all()
    by_topic: dict[int, list[PastQuestion]] = defaultdict(list)
    for q in pqs:
        if q.topic_id:
            by_topic[q.topic_id].append(q)
    return {
        "topics": [
            {
                "id": t.id,
                "name": t.name,
                "subtopics": [s.name for s in subs[t.id]],
                "past_paper_frequency": t.past_paper_frequency,
                "weightage_pct": round(t.weightage * 100, 1),
                "past_questions": [{"text": q.text, "similarity": q.similarity} for q in by_topic.get(t.id, [])],
            }
            for t in tops
        ],
        "total_past_questions": len(pqs),
        "mapped_questions": sum(1 for q in pqs if q.topic_id),
        "unmapped_questions": sum(1 for q in pqs if not q.topic_id),
    }


# ============================================================================ quiz
def _history(db: Session, user_id: int) -> dict[int, list[tuple[int, TopicResult]]]:
    rows = db.execute(
        select(QuizAttempt.number, TopicResult)
        .join(TopicResult, TopicResult.attempt_id == QuizAttempt.id)
        .where(TopicResult.user_id == user_id, QuizAttempt.status == "submitted")
        .order_by(QuizAttempt.number)
    ).all()
    hist: dict[int, list[tuple[int, TopicResult]]] = defaultdict(list)
    for num, tr in rows:
        hist[tr.topic_id].append((num, tr))
    return hist


def generate_quiz(db: Session, user: User, topic_ids: list[int] | None, per_topic: int, weak_only: bool) -> dict:
    tops, subs = _active_topics(db, user.id)
    if not tops:
        raise ValueError("No topic map yet. Upload a syllabus first.")
    if topic_ids:
        tops = [t for t in tops if t.id in topic_ids]
    if weak_only:
        status = {r["id"]: r["status"] for r in gap_report(db, user)["topics"]}
        tops = [t for t in tops if status.get(t.id) != "Strong"]
    if not tops:
        raise ValueError("Nothing to test: every selected topic is already Strong.")

    # drop abandoned, unsubmitted quizzes so they don't pile up
    stale = db.scalars(select(QuizAttempt).where(QuizAttempt.user_id == user.id, QuizAttempt.status == "open")).all()
    for a in stale:
        db.execute(delete(QuizQuestion).where(QuizQuestion.attempt_id == a.id))
        db.delete(a)
    db.flush()

    attempt = QuizAttempt(user_id=user.id, number=0, status="open", meta={"engine": rag.engine_name(), "skipped": []})
    db.add(attempt)
    db.flush()

    made = 0
    skipped: list[str] = []
    for t in tops:
        names = [s.name for s in subs[t.id]]
        # STAGE A: retrieval, restricted to this user's Study Material
        blocks = rag.retrieve(user.id, f"{t.name}. {', '.join(names)}", doc_type="Study Material", top_k=5)
        if not blocks:
            skipped.append(t.name)
            continue
        past = {q.sentence for q in db.scalars(select(QuizQuestion).where(QuizQuestion.user_id == user.id, QuizQuestion.topic_id == t.id)).all()}
        # STAGE B: generation sees only `blocks`
        qs = rag.generate_questions(t.name, names, blocks, per_topic, avoid_sentences=past)
        if len(qs) < per_topic:  # notes exhausted: allow a repeat rather than a thin topic
            qs += rag.generate_questions(t.name, names, blocks, per_topic - len(qs), avoid_sentences={q["sentence"] for q in qs})
        for q in qs:
            db.add(QuizQuestion(attempt_id=attempt.id, user_id=user.id, topic_id=t.id, **q))
            made += 1
    if made == 0:
        db.rollback()
        raise ValueError("Could not build any questions. Upload study material that covers your syllabus topics.")
    attempt.total = made
    attempt.meta = {"engine": rag.engine_name(), "skipped": skipped}
    db.commit()
    return serialize_attempt(db, attempt, reveal=False)


def serialize_attempt(db: Session, attempt: QuizAttempt, reveal: bool) -> dict:
    qs = db.scalars(select(QuizQuestion).where(QuizQuestion.attempt_id == attempt.id).order_by(QuizQuestion.id)).all()
    topics = {t.id: t.name for t in db.scalars(select(Topic).where(Topic.user_id == attempt.user_id)).all()}
    answers = {a.question_id: a for a in db.scalars(select(AttemptAnswer).where(AttemptAnswer.attempt_id == attempt.id)).all()}
    out = []
    for q in qs:
        item = {
            "id": q.id, "topic_id": q.topic_id, "topic": topics.get(q.topic_id, ""), "subtopic": q.subtopic, "qtype": q.qtype,
            "question": q.question, "options": q.options, "citation": q.citation, "section": q.section,
        }
        if reveal:
            a = answers.get(q.id)
            item.update({"correct_answer": q.correct_answer, "explanation": q.explanation, "your_answer": a.response if a else "", "is_correct": a.is_correct if a else False, "feedback": a.feedback if a else "", "source_text": q.source_text})
        out.append(item)
    return {
        "id": attempt.id, "number": attempt.number, "status": attempt.status, "total": len(out), "correct": attempt.correct,
        "score_pct": round(100 * attempt.correct / len(out), 1) if out and attempt.status == "submitted" else None,
        "submitted_at": iso(attempt.submitted_at), "engine": (attempt.meta or {}).get("engine"), "skipped_topics": (attempt.meta or {}).get("skipped", []), "questions": out,
    }


def submit_attempt(db: Session, user: User, attempt: QuizAttempt, answers: dict[str, str]) -> dict:
    if attempt.status != "open":
        raise ValueError("This quiz was already submitted.")
    before = {r["id"]: r["accuracy_pct"] for r in gap_report(db, user)["topics"]}
    qs = db.scalars(select(QuizQuestion).where(QuizQuestion.attempt_id == attempt.id).order_by(QuizQuestion.id)).all()
    topic_names = {t.id: t.name for t in db.scalars(select(Topic).where(Topic.user_id == user.id)).all()}

    items = [
        {"question_id": q.id, "qtype": q.qtype, "question": q.question, "options": q.options, "correct_answer": q.correct_answer,
         "explanation": q.explanation, "source_text": q.source_text, "citation": q.citation, "section": q.section, "response": (answers.get(str(q.id)) or "").strip()}
        for q in qs
    ]
    verdicts = rag.evaluate_answers(items)

    per_topic: dict[int, dict] = defaultdict(lambda: {"correct": 0, "total": 0, "misses": []})
    for q, it in zip(qs, items):
        v = verdicts[q.id]
        db.add(AttemptAnswer(attempt_id=attempt.id, question_id=q.id, response=it["response"], is_correct=v["is_correct"], feedback=v["feedback"]))
        bucket = per_topic[q.topic_id]
        bucket["total"] += 1
        if v["is_correct"]:
            bucket["correct"] += 1
        else:
            bucket["misses"].append({"subtopic": q.subtopic, "question": q.question, "student_answer": it["response"], "correct_answer": q.correct_answer, "citation": q.citation, "fact": q.explanation})

    for tid, b in per_topic.items():
        reason = rag.generate_reason(topic_names.get(tid, "this topic"), b["correct"], b["total"], b["misses"])
        db.add(TopicResult(
            user_id=user.id, attempt_id=attempt.id, topic_id=tid, correct=b["correct"], total=b["total"], accuracy=b["correct"] / b["total"], reason=reason,
            missed_subtopics=list(dict.fromkeys(m["subtopic"] for m in b["misses"] if m["subtopic"] and m["subtopic"] != "General")),
            review_sources=list(dict.fromkeys(m["citation"] for m in b["misses"])),
        ))

    done = db.scalar(select(func.count()).select_from(QuizAttempt).where(QuizAttempt.user_id == user.id, QuizAttempt.status == "submitted")) or 0
    attempt.number = done + 1
    attempt.status = "submitted"
    attempt.submitted_at = utcnow()
    attempt.total = len(qs)
    attempt.correct = sum(b["correct"] for b in per_topic.values())
    db.commit()

    plan_update = refresh_plan_after_attempt(db, user, attempt, before)
    review = serialize_attempt(db, attempt, reveal=True)
    review["topic_results"] = [
        {"topic_id": tid, "topic": topic_names.get(tid, ""), "correct": b["correct"], "total": b["total"], "accuracy_pct": round(100 * b["correct"] / b["total"], 1), "previous_accuracy_pct": before.get(tid)}
        for tid, b in per_topic.items()
    ]
    review["plan_update"] = plan_update
    review["plan_changes"] = plan_update["changes"] if plan_update else []
    return review


def list_attempts(db: Session, user: User) -> list[dict]:
    rows = db.scalars(select(QuizAttempt).where(QuizAttempt.user_id == user.id, QuizAttempt.status == "submitted").order_by(QuizAttempt.number)).all()
    return [{"id": a.id, "number": a.number, "correct": a.correct, "total": a.total, "score_pct": round(100 * a.correct / a.total, 1) if a.total else 0, "submitted_at": iso(a.submitted_at)} for a in rows]


# ============================================================================ gap report (the main output)
def gap_report(db: Session, user: User) -> dict:
    tops, subs = _active_topics(db, user.id)
    hist = _history(db, user.id)
    n_topics = max(len(tops), 1)
    total_pq = sum(t.past_paper_frequency for t in tops)
    rows = []
    for t in tops:
        h = hist.get(t.id, [])
        freq = t.past_paper_frequency
        base = {
            "id": t.id, "name": t.name, "subtopics": [s.name for s in subs[t.id]], "past_paper_frequency": freq, "weightage_pct": round(t.weightage * 100, 1),
            "history": [{"attempt": n, "accuracy_pct": round(r.accuracy * 100, 1)} for n, r in h],
        }
        if h:
            _, last = h[-1]
            cls = classify_topic_gap(last.correct, last.total, freq)
            prev = round(h[-2][1].accuracy * 100, 1) if len(h) >= 2 else None
            rows.append({**base, "status": cls["status"], "badge_color": cls["badge_color"], "accuracy_pct": cls["accuracy_pct"], "correct": last.correct, "total": last.total,
                         "priority_score": cls["priority_score"], "reason": last.reason, "missed_subtopics": last.missed_subtopics, "review_sources": last.review_sources,
                         "assessed": True, "previous_accuracy_pct": prev, "trend_pct": round(cls["accuracy_pct"] - prev, 1) if prev is not None else None})
        else:
            high = total_pq > 0 and freq > 0 and t.weightage >= 1 / n_topics
            share = f"{round(t.weightage * 100)}% of your mapped past-paper questions ({freq} of {total_pq})" if total_pq else "no past-paper data"
            if high:
                rows.append({**base, "status": "Weak", "badge_color": "red", "accuracy_pct": None, "correct": 0, "total": 0, "priority_score": priority_score(0.0, freq),
                             "reason": f"Not tested yet, but this topic is {share}. Treated as weak until you take a quiz.", "missed_subtopics": [], "review_sources": [], "assessed": False, "previous_accuracy_pct": None, "trend_pct": None})
            else:
                rows.append({**base, "status": "Unassessed", "badge_color": "gray", "accuracy_pct": None, "correct": 0, "total": 0, "priority_score": priority_score(0.5, freq),
                             "reason": "Not tested yet. Take a diagnostic quiz to find out where you stand.", "missed_subtopics": [], "review_sources": [], "assessed": False, "previous_accuracy_pct": None, "trend_pct": None})
    order = {"Weak": 0, "Medium": 1, "Unassessed": 2, "Strong": 3}
    rows.sort(key=lambda r: (order[r["status"]], -r["priority_score"]))

    assessed = [r for r in rows if r["assessed"]]
    wsum = sum(max(r["weightage_pct"], 2.0) for r in assessed)
    readiness = round(sum(max(r["weightage_pct"], 2.0) * r["accuracy_pct"] for r in assessed) / wsum, 1) if wsum else None
    attempts = list_attempts(db, user)
    return {
        "topics": rows,
        "counts": {s: sum(1 for r in rows if r["status"] == s) for s in ("Weak", "Medium", "Strong", "Unassessed")},
        "coverage_pct": round(100 * len(assessed) / n_topics, 1) if tops else 0,
        "readiness_pct": readiness,
        "latest_attempt": attempts[-1] if attempts else None,
        "attempts_taken": len(attempts),
    }


# ============================================================================ adaptive revision plan
def _round5(x: float) -> int:
    return max(5, int(round(x / 5.0)) * 5)


def _plan_sources(user_id: int, row: dict) -> list[str]:
    if row["review_sources"]:
        return row["review_sources"][:3]
    blocks = rag.retrieve(user_id, f"{row['name']}. {', '.join(row['subtopics'])}", top_k=3)
    return list(dict.fromkeys(f"{b['citation']}" + (f" ({b['section']})" if b["section"] else "") for b in blocks))[:3]


def build_plan(db: Session, user: User, days: int, hours_per_day: float, trigger: str = "Created by student", changes_from: dict | None = None) -> dict:
    report = gap_report(db, user)
    rows = report["topics"]
    if not rows:
        raise ValueError("No topics yet. Upload a syllabus first.")
    day_cap = int(hours_per_day * 60)
    budget = day_cap * days
    checkpoint = min(20, day_cap // 3) if days >= 2 or budget >= 90 else 0
    available = budget - checkpoint

    mastered = [r for r in rows if r["status"] == "Strong"]
    todo = sorted([r for r in rows if r["status"] != "Strong"], key=lambda r: -r["priority_score"])

    need = {r["id"]: _round5(max(25, r["priority_score"] * 45)) for r in todo}
    total_need = sum(need.values())
    alloc: dict[int, int] = {}
    deferred: list[str] = []
    if total_need > available:
        scale = available / total_need
        remaining = available
        for r in todo:
            m = max(15, _round5(need[r["id"]] * scale))
            if m > remaining:
                m = remaining // 5 * 5
            if m < 15:
                deferred.append(r["name"])
                continue
            alloc[r["id"]] = m
            remaining -= m
    else:
        alloc = dict(need)
        spare = available - total_need
        for r in todo:  # spare time goes to the highest-priority topics first, capped at +100%
            extra = min(spare // 5 * 5, _round5(need[r["id"]] * 1.0))
            if extra >= 5:
                alloc[r["id"]] += extra
                spare -= extra
    used = sum(alloc.values())
    spare_minutes = max(0, available - used)

    recap: dict[int, int] = {}
    for r in mastered:  # mastered topics are dropped; spare time buys a 10-minute recap
        if spare_minutes >= 10:
            recap[r["id"]] = 10
            spare_minutes -= 10

    tips = rag.generate_plan_tips([{"topic_id": r["id"], "name": r["name"], "status": r["status"], "accuracy_pct": r["accuracy_pct"], "reason": r["reason"], "sources": _plan_sources(user.id, r)} for r in todo if r["id"] in alloc])
    by_id = {r["id"]: r for r in rows}

    past_qs: dict[int, list[str]] = defaultdict(list)
    for q in db.scalars(select(PastQuestion).where(PastQuestion.user_id == user.id, PastQuestion.topic_id.is_not(None))).all():
        past_qs[q.topic_id].append(q.text)

    def session(r: dict, minutes: int, kind: str = "study") -> dict:
        focus = r["missed_subtopics"] or r["subtopics"][:3]
        tip = {"study": tips.get(r["id"], ""),
               "practice": "Close your notes and answer these past-paper questions from memory, then check yourself against the cited pages.",
               "recap": "Quick recap: skim your own summary notes. You scored well here, so just keep it fresh."}[kind]
        out = {"kind": kind, "topic_id": r["id"], "name": r["name"], "minutes": minutes, "status": r["status"], "accuracy_pct": r["accuracy_pct"], "priority_score": r["priority_score"],
               "focus": focus, "sources": _plan_sources(user.id, r), "tip": tip, "part": None}
        if kind == "practice":
            out["practice_questions"] = past_qs.get(r["id"], [])[:3]
        return out

    # Pace the work evenly (a soft daily load) instead of cramming day 1; the hard cap is the student's real limit.
    ordered_alloc = sorted(alloc.items(), key=lambda kv: -by_id[kv[0]]["priority_score"])
    planned_total = sum(alloc.values()) + sum(recap.values())
    soft_load = min(day_cap, int(-(-planned_total // days) // 5 * 5) + 20)
    hard = [day_cap] * days
    soft = [soft_load] * days
    if checkpoint:
        hard[-1] -= checkpoint
        soft[-1] = min(soft[-1], hard[-1])
    used = [0] * days
    schedule: list[list[dict]] = [[] for _ in range(days)]
    first_day: dict[int, int] = {}

    def place(r: dict, minutes: int, kind: str, order: list[int]) -> int:
        left = minutes
        for limit in (soft, hard):  # fill to the soft load first, then up to the hard limit
            for d in order:
                room = limit[d] - used[d]
                if left <= 0:
                    break
                if room < 5:
                    continue
                take = min(left, room)
                schedule[d].append(session(r, take, kind))
                used[d] += take
                left -= take
                first_day.setdefault((r["id"], kind), d)
        return left

    split_topics: dict[int, tuple[int, int]] = {}
    for tid, m in ordered_alloc:
        if m >= 40 and days >= 3:
            study = _round5(m * 0.6)
            split_topics[tid] = (study, m - study)
        else:
            split_topics[tid] = (m, 0)
    for tid, (study, _) in split_topics.items():
        left = place(by_id[tid], study, "study", list(range(days)))
        if left > 0:
            deferred.append(by_id[tid]["name"])
    for tid, (_, practice) in split_topics.items():
        if practice:  # spaced active recall: at least two days after the first study block
            start = min(first_day.get((tid, "study"), 0) + 2, days - 1)
            order = list(range(start, days)) + list(range(start - 1, -1, -1))
            if place(by_id[tid], practice, "practice", order) > 0:
                deferred.append(by_id[tid]["name"] + " (practice)")
    for tid in recap:
        place(by_id[tid], recap[tid], "recap", list(range(min(2, days - 1), days)) + list(range(0, min(2, days - 1))))

    kind_order = {"study": 0, "practice": 1, "recap": 2}
    for day in schedule:
        day.sort(key=lambda s: (kind_order[s["kind"]], -(s["priority_score"] or 0)))
    parts: dict[tuple, list[dict]] = defaultdict(list)  # label split sessions "1/2"
    for day in schedule:
        for s in day:
            parts[(s["topic_id"], s["kind"])].append(s)
    for group in parts.values():
        if len(group) > 1:
            for i, s in enumerate(group, 1):
                s["part"] = f"{i}/{len(group)}"

    if checkpoint:
        weak_names = [r["name"] for r in todo[:3]]
        schedule[-1].append({"kind": "checkpoint", "topic_id": None, "name": "Checkpoint: retake the diagnostic quiz", "minutes": checkpoint, "status": "", "accuracy_pct": None, "priority_score": None,
                             "focus": weak_names, "sources": [], "tip": "Retake the quiz on your weak topics. Your plan will re-balance automatically.", "part": None})

    new_minutes: dict[int, int] = defaultdict(int)
    for day in schedule:
        for s in day:
            if s["topic_id"] and s["kind"] in ("study", "practice"):
                new_minutes[s["topic_id"]] += s["minutes"]
    plan = {
        "inputs": {"days": days, "hours_per_day": hours_per_day},
        "days": [{"day": i + 1, "total_minutes": sum(s["minutes"] for s in day), "sessions": day} for i, day in enumerate(schedule)],
        "totals": {"budget_minutes": budget, "planned_minutes": sum(s["minutes"] for day in schedule for s in day), "spare_minutes": spare_minutes},
        "focus_topics": [r["name"] for r in todo[:3] if r["id"] in alloc],
        "mastered": [r["name"] for r in mastered],
        "deferred": deferred,
        "minutes_by_topic": {str(k): v for k, v in new_minutes.items()},
        "changes": _plan_changes(db, user, rows, by_id, new_minutes, changes_from),
    }
    db.add(RevisionPlan(user_id=user.id, days=days, hours_per_day=hours_per_day, plan=plan, trigger=trigger))
    db.commit()
    return get_plan(db, user)


def _plan_changes(db: Session, user: User, rows: list[dict], by_id: dict, new_minutes: dict[int, int], before_acc: dict | None) -> list[str]:
    prev = db.scalar(select(RevisionPlan).where(RevisionPlan.user_id == user.id).order_by(RevisionPlan.id.desc()))
    out: list[str] = []
    if before_acc:
        for r in rows:
            b, a = before_acc.get(r["id"]), r["accuracy_pct"]
            if b is not None and a is not None and a != b:
                out.append(f"{r['name']}: {b:g}% → {a:g}% ({'improved' if a > b else 'dropped'})")
    if prev:
        old = {int(k): v for k, v in (prev.plan.get("minutes_by_topic") or {}).items()}
        for tid in set(old) | set(new_minutes):
            name = by_id[tid]["name"] if tid in by_id else "A topic"
            o, n = old.get(tid, 0), new_minutes.get(tid, 0)
            if o and not n:
                out.append(f"{name} removed from the schedule (was {o} min)")
            elif n < o:
                out.append(f"{name} shortened: {o} → {n} min")
            elif n > o and o:
                out.append(f"{name} extended: {o} → {n} min")
            elif n and not o:
                out.append(f"{name} added: {n} min")
    return out


def get_plan(db: Session, user: User) -> dict | None:
    plans = db.scalars(select(RevisionPlan).where(RevisionPlan.user_id == user.id).order_by(RevisionPlan.id)).all()
    if not plans:
        return None
    p = plans[-1]
    return {"id": p.id, "version": len(plans), "trigger": p.trigger, "created_at": iso(p.created_at), **p.plan,
            "history": [{"version": i + 1, "trigger": q.trigger, "created_at": iso(q.created_at), "planned_minutes": q.plan["totals"]["planned_minutes"]} for i, q in enumerate(plans)][-6:]}


def refresh_plan_after_attempt(db: Session, user: User, attempt: QuizAttempt, before_acc: dict) -> dict | None:
    last = db.scalar(select(RevisionPlan).where(RevisionPlan.user_id == user.id).order_by(RevisionPlan.id.desc()))
    if not last:
        return None
    plan = build_plan(db, user, last.days, last.hours_per_day, trigger=f"Auto-updated after Attempt {attempt.number}", changes_from=before_acc)
    return {"version": plan["version"], "trigger": plan["trigger"], "changes": plan["changes"]}


# ============================================================================ tutor chat
def tutor_chat(db: Session, user: User, message: str, topic_id: int | None) -> dict:
    """Same two stages as everything else: retrieve first, then generate from only what came back."""
    topic = db.get(Topic, topic_id) if topic_id else None
    if topic and topic.user_id != user.id:
        topic = None
    query = f"{topic.name}. {message}" if topic else message
    blocks = rag.retrieve(user.id, query, doc_type="Study Material", top_k=4)  # Stage A
    out = rag.generate_tutor_answer(message, topic.name if topic else None, blocks)  # Stage B
    out["retrieved"] = [{"citation": b["citation"], "section": b["section"], "score": b["score"]} for b in blocks]
    return out


# ============================================================================ progress dashboard
def progress(db: Session, user: User) -> dict:
    attempts = list_attempts(db, user)
    tops, _ = _active_topics(db, user.id)
    hist = _history(db, user.id)
    names = {t.id: t.name for t in tops}
    series = []
    for a in attempts:
        row = {"attempt": a["number"], "overall": a["score_pct"]}
        for tid, h in hist.items():
            for n, r in h:
                if n == a["number"] and tid in names:
                    row[names[tid]] = round(r.accuracy * 100, 1)
        series.append(row)
    per_topic = []
    for t in tops:
        h = hist.get(t.id, [])
        if h:
            first, last = round(h[0][1].accuracy * 100, 1), round(h[-1][1].accuracy * 100, 1)
            per_topic.append({"id": t.id, "name": t.name, "first": first, "latest": last, "change": round(last - first, 1), "attempts": len(h)})
    return {
        "attempts": attempts, "series": series, "topics": [t.name for t in tops], "per_topic": per_topic,
        "overall_delta": round(attempts[-1]["score_pct"] - attempts[0]["score_pct"], 1) if len(attempts) >= 2 else None,
    }


# ============================================================================ demo data
def wipe_user_data(db: Session, user: User) -> None:
    qids = select(QuizAttempt.id).where(QuizAttempt.user_id == user.id)
    db.execute(delete(AttemptAnswer).where(AttemptAnswer.attempt_id.in_(qids)))
    db.execute(delete(TopicResult).where(TopicResult.user_id == user.id))
    db.execute(delete(QuizQuestion).where(QuizQuestion.user_id == user.id))
    db.execute(delete(QuizAttempt).where(QuizAttempt.user_id == user.id))
    db.execute(delete(RevisionPlan).where(RevisionPlan.user_id == user.id))
    db.execute(delete(PastQuestion).where(PastQuestion.user_id == user.id))
    db.execute(delete(Topic).where(Topic.user_id == user.id, Topic.parent_id.is_not(None)))
    db.execute(delete(Topic).where(Topic.user_id == user.id))
    db.execute(delete(Chunk).where(Chunk.user_id == user.id))
    for d in db.scalars(select(Document).where(Document.user_id == user.id)).all():
        Path(d.stored_path).unlink(missing_ok=True)
        db.delete(d)
    db.commit()
    try:
        rag._chroma.delete_collection(f"user_{user.id}_{rag.EMBED_PROVIDER}")
    except Exception:
        pass


SAMPLE_FILES = [
    ("Biology_Syllabus.txt", "Syllabus"),
    ("Biology_Notes_Cell_and_Energy.pdf", "Study Material"),
    ("Biology_Notes_Genetics.txt", "Study Material"),
    ("Biology_Past_Paper_2024.pdf", "Past Papers"),
    ("Biology_Past_Paper_2023.txt", "Past Papers"),
]

# How many of 3 questions the scripted "student" gets right per topic in the two history attempts.
_HISTORY_SCRIPT = {"cell structure": (2, 3), "photosynthesis": (0, 1), "respiration": (1, 2), "enzyme": (1, 3), "cell division": (2, 3), "dna": (0, 1)}


def load_sample_course(db: Session, user: User, with_history: bool = True) -> dict:
    wipe_user_data(db, user)
    for fname, dtype in SAMPLE_FILES:
        ingest_document(db, user, SAMPLE_DIR / fname, fname, dtype)
    summary = build_topic_map(db, user)
    if with_history:
        simulate_history(db, user)
        build_plan(db, user, days=5, hours_per_day=2, trigger="Initial plan after Attempt 2")
    return summary


def simulate_history(db: Session, user: User) -> None:
    """Two scripted attempts through the real pipeline, so the dashboard, gap report and plan are populated."""
    topics = {t.id: t.name.lower() for t in _active_topics(db, user.id)[0]}
    for step in (0, 1):
        quiz = generate_quiz(db, user, None, 3, False)
        seen: dict[int, int] = defaultdict(int)
        answers: dict[str, str] = {}
        for q in quiz["questions"]:
            target = next((v[step] for k, v in _HISTORY_SCRIPT.items() if k in topics.get(q["topic_id"], "")), (1, 2)[step])
            row = db.get(QuizQuestion, q["id"])
            if seen[q["topic_id"]] < target:
                answers[str(q["id"])] = row.correct_answer
            else:
                answers[str(q["id"])] = next((o for o in row.options if o != row.correct_answer), "not sure")
            seen[q["topic_id"]] += 1
        review = submit_attempt(db, user, db.get(QuizAttempt, quiz["id"]), answers)
        att = db.get(QuizAttempt, review["id"])
        att.submitted_at = utcnow() - timedelta(days=6 - step * 3)
        db.commit()


def user_state(db: Session, user: User) -> dict:
    """What the app shell needs to decide where to send the student after login."""
    return {
        "documents": db.scalar(select(func.count()).select_from(Document).where(Document.user_id == user.id)) or 0,
        "topics": len(_active_topics(db, user.id)[0]),
        "attempts": db.scalar(select(func.count()).select_from(QuizAttempt).where(QuizAttempt.user_id == user.id, QuizAttempt.status == "submitted")) or 0,
        "has_plan": db.scalar(select(func.count()).select_from(RevisionPlan).where(RevisionPlan.user_id == user.id)) > 0,
    }
