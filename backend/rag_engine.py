"""RAG engine: the strict separation the whole project is built around.

    ┌─────────────────────────┐        ┌──────────────────────────────┐
    │  STAGE A: RETRIEVAL     │        │  STAGE B: GENERATION         │
    │  deterministic, no LLM  │ ─────▶ │  sees ONLY what A returned   │
    │  ChromaDB vector search │ blocks │  LLM (Gemini) or offline     │
    │  filtered by user+type  │        │  engine; citations come from │
    └─────────────────────────┘        │  metadata, never from the LLM│
                                       └──────────────────────────────┘

Rules enforced in code (not just in prompts):
  * Every `generate_*` function takes `blocks` (the output of `retrieve`) and nothing else about the
    course content. They never touch ChromaDB or the database.
  * Citation strings are built here from chunk metadata. The model only says *which numbered block*
    it used, so it cannot invent a filename or page.
  * If retrieval finds nothing above the similarity floor, generation is skipped and the caller
    gets "the material does not cover it" instead of a guess.
"""
from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from typing import TypeVar

import chromadb
from pydantic import BaseModel

from . import offline_engine as offline
from .config import (
    CHROMA_DIR,
    EMBED_PROVIDER,
    GEMINI_API_KEY,
    GEMINI_EMBED_MODEL,
    GEMINI_MODEL,
    MIN_SIMILARITY,
    USE_LLM,
)
from .models import (
    EvalBatch,
    GenQuestion,
    GenQuiz,
    PastQuestionList,
    PlanTips,
    Reason,
    TopicTree,
    TutorAnswer,
)
from .textutils import tokenize

T = TypeVar("T", bound=BaseModel)

NOT_COVERED = "The uploaded material does not cover this."

# =====================================================================================
# Embeddings
# =====================================================================================
LOCAL_DIM = 2048


def _local_embed(text: str) -> list[float]:
    """Hashed bag of stemmed unigrams + bigrams (sublinear tf, L2-normalised).
    Runs offline, is deterministic, and is plenty for matching short topic names to notes."""
    toks = tokenize(text)
    feats: Counter[str] = Counter(toks)
    for a, b in zip(toks, toks[1:]):
        feats[f"{a}_{b}"] += 0.6
    vec = [0.0] * LOCAL_DIM
    for tok, tf in feats.items():
        h = int(hashlib.md5(tok.encode()).hexdigest(), 16)
        sign = 1.0 if (h >> 40) & 1 else -1.0
        vec[h % LOCAL_DIM] += sign * (1.0 + math.log(tf)) if tf >= 1 else sign * tf
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


_gemini_client = None


def _gemini():
    global _gemini_client
    if _gemini_client is None:
        from google import genai

        _gemini_client = genai.Client(api_key=GEMINI_API_KEY)
    return _gemini_client


def embed(texts: list[str], is_query: bool = False) -> list[list[float]]:
    if not texts:
        return []
    if EMBED_PROVIDER == "gemini":
        try:
            from google.genai import types

            out: list[list[float]] = []
            for i in range(0, len(texts), 90):
                resp = _gemini().models.embed_content(
                    model=GEMINI_EMBED_MODEL,
                    contents=texts[i : i + 90],
                    config=types.EmbedContentConfig(
                        task_type="RETRIEVAL_QUERY" if is_query else "RETRIEVAL_DOCUMENT"
                    ),
                )
                out.extend(e.values for e in resp.embeddings)
            return out
        except Exception as exc:  # network / quota: keep the app usable
            print(f"[rag] Gemini embedding failed ({exc!s:.120}); using local embeddings for this call")
    return [_local_embed(t) for t in texts]


# =====================================================================================
# Vector store (one collection per user + embedding family, so vectors never get mixed)
# =====================================================================================
_chroma = chromadb.PersistentClient(path=str(CHROMA_DIR))


def _collection(user_id: int):
    return _chroma.get_or_create_collection(
        name=f"user_{user_id}_{EMBED_PROVIDER}", metadata={"hnsw:space": "cosine"}
    )


def index_chunks(user_id: int, document_id: int, chunks: list[dict]) -> list[str]:
    """Embed and store chunks. Returns the chunk ids (also saved in SQLite so the index is rebuildable)."""
    if not chunks:
        return []
    col = _collection(user_id)
    ids = [f"u{user_id}-d{document_id}-c{c['metadata']['idx']}" for c in chunks]
    texts = [c["text"] for c in chunks]
    metas = [{**c["metadata"], "user_id": user_id, "document_id": document_id} for c in chunks]
    # Contextual embedding: the section heading is part of what the vector "means" ("4.3 Factors Affecting Enzyme
    # Activity"), so same-named sub-headings in different chapters stop colliding. Stored text stays verbatim.
    embed_inputs = [f"{c['metadata']['section']}. {c['text']}" if c["metadata"].get("section") else c["text"] for c in chunks]
    col.upsert(ids=ids, documents=texts, embeddings=embed(embed_inputs), metadatas=metas)
    return ids


def delete_document(user_id: int, document_id: int) -> None:
    _collection(user_id).delete(where={"document_id": document_id})


def collection_count(user_id: int) -> int:
    return _collection(user_id).count()


# =====================================================================================
# STAGE A  -  RETRIEVAL  (deterministic; no LLM anywhere in this section)
# =====================================================================================
def citation_for(meta: dict) -> str:
    return f"{meta['filename']}, Page {meta['page']}"


def retrieve(
    user_id: int,
    query: str,
    doc_type: str = "Study Material",
    top_k: int = 4,
    min_similarity: float | None = None,
) -> list[dict]:
    """Return the top-k chunks (3-5 in practice) for `query`, strictly filtered to this user's
    documents of `doc_type`. Each block: {id, content, filename, page, section, citation, score}."""
    col = _collection(user_id)
    if col.count() == 0:
        return []
    floor = MIN_SIMILARITY if min_similarity is None else min_similarity
    res = col.query(
        query_embeddings=embed([query], is_query=True),
        n_results=top_k,
        where={"$and": [{"user_id": user_id}, {"doc_type": doc_type}]},
    )
    blocks = []
    scores = [1.0 - float(d) for d in res["distances"][0]]
    # Absolute floor (is this relevant at all?) + relative floor (is it close to the best hit?).
    # The relative floor stops a small topic from being padded with chunks from neighbouring chapters.
    floor = max(floor, 0.6 * max(scores, default=0.0))
    for cid, doc, meta, dist in zip(res["ids"][0], res["documents"][0], res["metadatas"][0], res["distances"][0]):
        score = round(1.0 - float(dist), 4)
        if score < floor:
            continue
        blocks.append(
            {
                "id": cid,
                "content": doc,
                "filename": meta["filename"],
                "page": meta["page"],
                "section": meta.get("section", ""),
                "citation": citation_for(meta),
                "score": score,
            }
        )
    return blocks


def retrieve_for_topic(user_id: int, topic: str, subtopics: list[str], cap: int = 5) -> list[dict]:
    """Stage A for a whole topic: one query per subtopic ("Enzymes. Enzyme Inhibition"), merged and de-duplicated.
    Single concatenated queries drift toward whichever chapter shares the most heading words; per-subtopic queries
    keep each hit anchored to the topic and guarantee every subtopic is represented. Still pure vector search."""
    queries = [f"{topic}. {s}" for s in subtopics] or [topic]
    best: dict[str, dict] = {}
    for q in queries:
        for b in retrieve(user_id, q, doc_type="Study Material", top_k=2):
            if b["id"] not in best or b["score"] > best[b["id"]]["score"]:
                best[b["id"]] = b
    return sorted(best.values(), key=lambda b: -b["score"])[:cap]


def match_questions_to_topics(
    entries: list[tuple[int, str]], questions: list[str]
) -> list[tuple[int | None, float]]:
    """Map each past-paper question to its closest syllabus topic by embedding cosine similarity.
    `entries` = [(topic_id, label_text)]; a topic may appear several times (its name, each subtopic,
    name+all subtopics) and the best-scoring label wins. Embeds everything once (batch), no LLM."""
    if not entries or not questions:
        return [(None, 0.0)] * len(questions)
    label_vecs = embed([label for _, label in entries])
    q_vecs = embed(questions, is_query=True)
    out: list[tuple[int | None, float]] = []
    for qv in q_vecs:
        best_id, best = None, -1.0
        for (tid, _), lv in zip(entries, label_vecs):
            s = sum(a * b for a, b in zip(qv, lv))
            if s > best:
                best_id, best = tid, s
        out.append((best_id, round(best, 4)))
    return out


# =====================================================================================
# STAGE B  -  GENERATION  (constrained synthesis; receives ONLY retrieved blocks)
# =====================================================================================
GROUNDING_RULES = (
    "Use ONLY the numbered context blocks provided. Do not use outside knowledge, even if you are sure. "
    "If the answer is not in the context, say the material does not cover it. "
    "Refer to sources only by their block number."
)


def _context(blocks: list[dict]) -> str:
    return "\n\n".join(
        f"[{i}] (file: {b['filename']}, page {b['page']}, section: {b['section'] or 'n/a'})\n{b['content']}"
        for i, b in enumerate(blocks, start=1)
    )


def _llm_json(prompt: str, schema: type[T]) -> T | None:
    """Call Gemini with a JSON schema. Returns None on any failure so callers can fall back."""
    if not USE_LLM:
        return None
    try:
        from google.genai import types

        resp = _gemini().models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json", response_schema=schema, temperature=0.3
            ),
        )
        return schema.model_validate_json(resp.text)
    except Exception as exc:
        print(f"[rag] LLM call failed ({exc!s:.150}); falling back to offline engine")
        return None


def engine_name() -> str:
    return f"Gemini ({GEMINI_MODEL}) + {EMBED_PROVIDER} embeddings" if USE_LLM else f"Offline engine + {EMBED_PROVIDER} embeddings"


# ---------- topic map (reads the Syllabus document; the syllabus *is* the source of truth) -----------
def generate_topic_tree(syllabus_text: str) -> TopicTree:
    prompt = (
        "Extract the syllabus structure below into a hierarchy of topics and subtopics. "
        "Keep the original wording and order. Do not add topics that are not in the text.\n\n"
        f"SYLLABUS:\n{syllabus_text[:12000]}"
    )
    return _llm_json(prompt, TopicTree) or offline.parse_syllabus(syllabus_text)


def generate_past_questions(paper_text: str) -> list[str]:
    prompt = (
        "List every individual exam question in the text below, one string per question, "
        "copied verbatim (merge sub-parts into their parent question). Skip instructions and headers.\n\n"
        f"PAPER:\n{paper_text[:14000]}"
    )
    out = _llm_json(prompt, PastQuestionList)
    return out.questions if out and out.questions else offline.parse_questions(paper_text)


# ---------- diagnostic questions -------------------------------------------------------------------
def generate_questions(
    topic: str, subtopics: list[str], blocks: list[dict], n: int, avoid_sentences: set[str] | None = None
) -> list[dict]:
    """Make `n` questions about `topic` from `blocks` only. Returns dicts ready to store, each with a
    metadata-derived citation. Empty list if there is nothing to ground on."""
    if not blocks:
        return []
    avoid_sentences = avoid_sentences or set()
    prompt = (
        f'You are a diagnostic exam writer. Write {n} questions on the topic "{topic}" '
        f"(subtopics: {', '.join(subtopics) or 'n/a'}). Make them {'mostly multiple-choice (4 options)' if n > 1 else 'multiple-choice'}"
        " with at most one short-answer question. Test understanding of facts stated in the context, not trivia.\n"
        f"{GROUNDING_RULES}\n"
        "For each question return: qtype ('mcq' or 'short'), subtopic, question, options (4 strings for mcq, empty for short), "
        "correct_answer (for mcq it must equal one option exactly), explanation (1-2 sentences saying why, quoting the context), "
        "source_id (the block number the answer comes from).\n"
        "Do not reuse these earlier questions' facts: "
        + " | ".join(list(avoid_sentences)[:6])
        + f"\n\nCONTEXT:\n{_context(blocks)}"
    )
    gen = _llm_json(prompt, GenQuiz)
    raw: list[GenQuestion] = gen.questions if gen else []
    questions = _validate_questions(raw, blocks, n)
    if len(questions) < n:  # LLM unavailable or returned too few valid ones
        have = {q["sentence"] for q in questions}
        extra = offline.make_questions(topic, subtopics, blocks, n - len(questions), avoid_sentences | have)
        questions.extend(extra)
    return questions[:n]


def _validate_questions(raw: list[GenQuestion], blocks: list[dict], n: int) -> list[dict]:
    out = []
    for q in raw:
        if not (1 <= q.source_id <= len(blocks)) or not q.question.strip():
            continue
        if q.qtype == "mcq":
            if len(q.options) < 3 or q.correct_answer not in q.options:
                continue
        elif q.qtype != "short":
            continue
        b = blocks[q.source_id - 1]
        out.append(
            {
                "qtype": q.qtype,
                "subtopic": q.subtopic,
                "question": q.question.strip(),
                "options": q.options if q.qtype == "mcq" else [],
                "correct_answer": q.correct_answer.strip(),
                "explanation": q.explanation.strip(),
                "citation": b["citation"],  # <- from metadata, not from the model
                "section": b["section"],
                "source_text": b["content"],
                "chunk_id": b["id"],
                "sentence": q.question.strip(),
            }
        )
        if len(out) == n:
            break
    return out


# ---------- answer evaluation -------------------------------------------------------------------
def evaluate_answers(items: list[dict]) -> dict[int, dict]:
    """items: [{question_id, qtype, question, options, correct_answer, explanation, source_text, citation, response}]
    MCQs are graded by exact match (deterministic, no LLM needed). Short answers are graded against the
    stored source chunk. Feedback always quotes the cited source."""
    verdicts: dict[int, dict] = {}
    short = []
    for it in items:
        if it["qtype"] == "mcq":
            ok = it["response"].strip() == it["correct_answer"].strip()
            verdicts[it["question_id"]] = {"is_correct": ok, "feedback": offline.mcq_feedback(it, ok)}
        else:
            short.append(it)
    if short:
        llm = None
        if USE_LLM:
            payload = "\n\n".join(
                f"question_id: {s['question_id']}\nQuestion: {s['question']}\nReference answer: {s['correct_answer']}\n"
                f"Source ({s['citation']}): {s['source_text']}\nStudent answer: {s['response'] or '(blank)'}"
                for s in short
            )
            llm = _llm_json(
                "Grade each short answer using ONLY the source excerpt and reference answer given. "
                "is_correct = the student's answer captures the key idea (wording can differ). "
                "feedback = 1-2 sentences: say why it is right or wrong and quote or paraphrase the source. "
                "Return one result per question_id.\n\n" + payload,
                EvalBatch,
            )
        by_id = {r.question_id: r for r in llm.results} if llm else {}
        for s in short:
            r = by_id.get(s["question_id"])
            if r:
                fb = r.feedback.strip()
                if s["citation"] not in fb:
                    fb += f" (Source: {s['citation']})"
                verdicts[s["question_id"]] = {"is_correct": r.is_correct, "feedback": fb}
            else:
                ok = offline.grade_short(s["response"], s["correct_answer"])
                verdicts[s["question_id"]] = {"is_correct": ok, "feedback": offline.short_feedback(s, ok)}
    return verdicts


# ---------- gap reasons & plan tips -------------------------------------------------------------
def generate_reason(topic: str, correct: int, total: int, misses: list[dict]) -> str:
    """misses: [{subtopic, question, student_answer, correct_answer, citation}]"""
    if not misses:
        return offline.reason_text(topic, correct, total, misses)
    prompt = (
        "You are a study diagnostician. In ONE or TWO sentences, state specifically what the student is getting wrong "
        f'in "{topic}" ({correct}/{total} correct). Name the concepts they missed and the source to re-read. '
        "Base this only on the missed questions below; do not add outside facts.\n\n"
        + "\n".join(
            f"- Q: {m['question']} | student said: {m['student_answer'] or '(blank)'} | correct: {m['correct_answer']} | source: {m['citation']}"
            for m in misses
        )
    )
    out = _llm_json(prompt, Reason)
    return out.reason.strip() if out and out.reason.strip() else offline.reason_text(topic, correct, total, misses)


def generate_plan_tips(items: list[dict]) -> dict[int, str]:
    """items: [{topic_id, name, status, accuracy_pct, reason, sources}] -> {topic_id: one-line study tip}"""
    out = _llm_json(
        "For each topic write ONE concrete study tip (max 25 words) that tells the student what to do first, "
        "based only on the diagnosis given. Return one tip per topic_id.\n\n"
        + "\n".join(f"topic_id {i['topic_id']}: {i['name']} [{i['status']}, {i['accuracy_pct']}%] diagnosis: {i['reason']}" for i in items),
        PlanTips,
    )
    tips = {t.topic_id: t.tip.strip() for t in out.tips} if out else {}
    return {i["topic_id"]: tips.get(i["topic_id"]) or offline.tip_text(i) for i in items}


# ---------- grounded tutor ---------------------------------------------------------------------
def generate_tutor_answer(question: str, topic: str | None, blocks: list[dict]) -> dict:
    """Answer ONLY from `blocks`. Returns {answer, covered, sources:[{citation, section, excerpt}]}."""
    if not blocks:
        return {"answer": f"{NOT_COVERED} Try uploading notes that include this, or rephrase using terms from your syllabus.", "covered": False, "sources": []}
    prompt = (
        "You are a patient tutor. Answer the student's question in 3-6 sentences, in simple language.\n"
        f"{GROUNDING_RULES}\n"
        "If the context does not contain the answer, set covered=false and say the material does not cover it. "
        "Return source_ids = the block numbers you used.\n\n"
        f"Topic focus: {topic or 'none'}\nQuestion: {question}\n\nCONTEXT:\n{_context(blocks)}"
    )
    out = _llm_json(prompt, TutorAnswer)
    if out:
        if not out.covered:
            return {"answer": f"{NOT_COVERED} {out.answer}".strip(), "covered": False, "sources": []}
        used = [blocks[i - 1] for i in out.source_ids if 1 <= i <= len(blocks)] or blocks[:1]
        return {"answer": out.answer.strip(), "covered": True, "sources": _sources(used)}
    ans = offline.tutor_answer(question, blocks)
    if not ans["covered"]:
        return {"answer": f"{NOT_COVERED} Closest match was {blocks[0]['citation']}, but it does not address your question.", "covered": False, "sources": []}
    return {"answer": ans["answer"], "covered": True, "sources": _sources(ans["used"])}


def _sources(blocks: list[dict]) -> list[dict]:
    seen, out = set(), []
    for b in blocks:
        if b["id"] in seen:
            continue
        seen.add(b["id"])
        out.append({"citation": b["citation"], "section": b["section"], "excerpt": b["content"][:280]})
    return out
