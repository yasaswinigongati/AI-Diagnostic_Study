"""Deterministic fallback for every generation task.

It obeys the same contract as the LLM path: it only reads the retrieved blocks it is handed, it never
invents a citation, and it says so when the material does not cover something. That means the full
Upload -> Test -> Diagnose -> Plan -> Re-test loop works with no API key (demo-proof for judges),
and the same code path is used to keep the app alive if the LLM call fails or is rate limited.
"""
from __future__ import annotations

import hashlib
import math
import random
import re

from .models import TopicNode, TopicTree
from .textutils import STOPWORDS, split_sentences, stem, tokenize

_WORD = re.compile(r"[A-Za-z][A-Za-z\-']+|\d+(?:\.\d+)?")
_MARKS = re.compile(r"[\(\[]\s*\d+\s*(?:marks?|hrs?|hours?|periods?|%)\s*[\)\]]", re.I)


# =============================================================================== syllabus
def parse_syllabus(text: str) -> TopicTree:
    top_num = re.compile(r"^(?:(?:unit|chapter|topic|module|section)\s*)?(\d+)\s*[.):\-–]\s*(.+)$", re.I)
    sub_num = re.compile(r"^(?:\d+\.\d+(?:\.\d+)*|[a-z]|[ivx]+)\s*[.)]?\s+(.+)$", re.I)
    bullet = re.compile(r"^[-•*·–▪○●]\s*(.+)$")
    title_words = re.compile(r"syllabus|curriculum|course|exam|semester|contents?|outline", re.I)

    lines = [l.strip() for l in text.splitlines() if l.strip()]
    has_numbers = any(top_num.match(l) and not re.match(r"^\d+\.\d+", l) for l in lines)
    topics: list[TopicNode] = []

    def split_inline(rest: str) -> tuple[str, list[str]]:
        rest = _MARKS.sub("", rest).strip(" .")
        if ":" in rest:
            name, tail = rest.split(":", 1)
            subs = [s.strip(" .") for s in re.split(r"[;,]", tail) if s.strip(" .")]
            return name.strip(), subs
        return rest, []

    for line in lines:
        m_sub_dec = re.match(r"^\d+\.\d+(?:\.\d+)*[.)]?\s+(.+)$", line)
        m_top = top_num.match(line)
        m_bul = bullet.match(line)
        if m_sub_dec and topics:
            topics[-1].subtopics.append(_MARKS.sub("", m_sub_dec.group(1)).strip(" ."))
        elif m_top and not m_sub_dec:
            name, subs = split_inline(m_top.group(2))
            topics.append(TopicNode(name=name, subtopics=subs))
        elif m_bul and topics:
            topics[-1].subtopics.append(_MARKS.sub("", m_bul.group(1)).strip(" ."))
        elif not has_numbers and not m_bul and len(line.split()) <= 9 and not line.endswith("."):
            if not topics and title_words.search(line):
                continue  # document title
            name, subs = split_inline(line)
            topics.append(TopicNode(name=name, subtopics=subs))
        elif sub_num.match(line) and topics and has_numbers:
            topics[-1].subtopics.append(_MARKS.sub("", sub_num.match(line).group(1)).strip(" ."))
    # tidy: unique, non-empty
    for t in topics:
        seen, subs = set(), []
        for s in t.subtopics:
            if s and s.lower() not in seen:
                seen.add(s.lower())
                subs.append(s)
        t.subtopics = subs
    return TopicTree(topics=[t for t in topics if t.name])


# =============================================================================== past papers
_Q_START = re.compile(r"^\s*(?:Q(?:uestion)?\.?\s*)?(\d{1,2})\s*[.):]\s+(\S.*)$", re.I)
_Q_VERBS = re.compile(r"^(explain|describe|define|state|what|why|how|discuss|compare|differentiate|calculate|derive|list|name|write|draw|distinguish|give|outline|justify)\b", re.I)


def parse_questions(text: str) -> list[str]:
    out: list[str] = []
    cur: list[str] | None = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        m = _Q_START.match(line)
        if m:
            if cur:
                out.append(" ".join(cur))
            cur = [m.group(2)]
        elif cur is not None and not re.match(r"^(section|part)\b", line, re.I):
            cur.append(line)
        elif cur is not None:
            out.append(" ".join(cur))
            cur = None
    if cur:
        out.append(" ".join(cur))
    if not out:  # un-numbered paper: fall back to sentences that read like questions
        for s in split_sentences(text):
            if s.endswith("?") or _Q_VERBS.match(s):
                out.append(s)
    cleaned = []
    for q in out:
        q = _MARKS.sub("", q)
        q = re.sub(r"\s*\(?\b\d+\s*marks?\)?\s*$", "", q, flags=re.I).strip()
        if len(q) >= 15:
            cleaned.append(q)
    return cleaned


# =============================================================================== questions
_DEFINITIONAL = re.compile(r"\b(is|are|called|known as|defined as|refers to|occurs?|produces?|requires?|converts?|consists?|results? in|causes?|stores?|releases?|takes? place|means?)\b", re.I)


def _norm(s: str) -> str:
    return re.sub(r"\W+", " ", s.lower()).strip()


# Words that read fine in a sentence but make poor answers/distractors (not domain vocabulary).
_GENERIC = set(
    """called process usually mainly typically example examples major small large larger smaller similar different particular certain
    overview introduction affect affects affecting factor factors cells turns needs stages stage grows divides increases decreases molecule molecules release releases effect effects rate various number parts forms forming makes using occurs takes place produces produce known enclosed prepares stacks shortest supply
    every about these those where which while their other after before again first three second always often sometimes mostly
    around inside outside within without whereas because therefore however another several single common general basic main
    function functions overall stores store happens happen gives give needs need uses used allows allow shape protection degrees reactions""".split()
)
_PRONOUN_START = {"it", "its", "this", "these", "they", "their", "that", "those", "he", "she", "such", "both", "also", "however", "thus", "therefore", "then"}


def _usable_term(w: str, banned_stems: set[str]) -> bool:
    lw = w.lower()
    if lw in STOPWORDS or lw in _GENERIC or stem(lw) in banned_stems:
        return False
    if re.fullmatch(r"\d+(\.\d+)?", w):
        return len(w) <= 6
    return len(w) >= 5 and not lw.endswith(("ly", "ed", "ing"))


def _candidate_terms(sentence: str, banned_stems: set[str]) -> list[str]:
    return [w for w in _WORD.findall(sentence) if _usable_term(w, banned_stems)]


def _term_score(term: str, sentence: str, freq: int = 1, official: bool = False) -> float:
    s = len(term) / 4.0
    if official:
        s += 2.0  # the word is part of the course's own vocabulary (topic, sub-topic or section heading)
    if freq >= 2:
        s += 2.5  # recurring vocabulary in this topic's notes = a real domain term
    if re.fullmatch(r"\d{4}", term):
        s -= 2.5  # years are trivia, not understanding
    elif re.fullmatch(r"\d+(\.\d+)?", term):
        s += 3.0
    if term[0].isupper() and not sentence.startswith(term):
        s += 1.5
    if "-" in term:
        s += 1.0
    return s


def _perturb_number(num: str, rng: random.Random) -> list[str]:
    try:
        v = float(num)
    except ValueError:
        return []
    is_int = "." not in num
    opts = {v * 2, v / 2 if v else 1, v + 1, v + 2, max(v - 1, 0), v * 3, v + 10}
    outs = []
    for o in opts:
        if o == v:
            continue
        outs.append(str(int(o)) if is_int and float(o).is_integer() else f"{o:.1f}".rstrip("0").rstrip("."))
    rng.shuffle(outs)
    return outs


def _cloze(sentence: str, term: str) -> str:
    return re.sub(rf"(?<![\w-]){re.escape(term)}(?![\w-])", "_____", sentence, count=1)


def _is_complete(sentence: str) -> bool:
    """False for fragments cut off by a chunk boundary (no end punctuation / starts mid-sentence)."""
    s = sentence.strip().lstrip("“\"(")
    return bool(s) and (s[0].isupper() or s[0].isdigit()) and sentence.strip().endswith((".", "!", "?", ".”", '."')) and len(s.split()) >= 8


def make_questions(topic: str, subtopics: list[str], blocks: list[dict], n: int, avoid: set[str]) -> list[dict]:
    topic_toks = set(tokenize(topic))
    sub_toks = [(s, set(tokenize(s))) for s in subtopics]
    avoid_n = {_norm(a) for a in avoid}

    # How often each word recurs across this topic's retrieved text: recurring words are domain vocabulary.
    freq: dict[str, int] = {}
    for b in blocks:
        for s in split_sentences(b["content"]):
            for st in {stem(w.lower()) for w in _WORD.findall(s)}:
                freq[st] = freq.get(st, 0) + 1
    on_topic = topic_toks | {t for _, st in sub_toks for t in st}
    # Words that identify the topic. Heading boilerplate ("Factors Affecting ...") appears in every chapter, so it can't count.
    boilerplate = {stem(w) for w in _GENERIC | {"versus", "what", "type", "types"}}
    core = (topic_toks | {t for _, st in sub_toks for t in st}) - boilerplate
    vocab = on_topic | {t for b in blocks for t in tokenize(b["section"])}  # official course vocabulary

    scored, scored_all = [], []  # (score, sentence, block)
    for bi, b in enumerate(blocks):
        for s in split_sentences(b["content"]):
            if not (45 <= len(s) <= 280) or _norm(s) in avoid_n or s.endswith("?") or not _is_complete(s):
                continue
            if s.split()[0].lower().strip("“\"(") in _PRONOUN_START:
                continue  # "It has two main parts..." makes no sense without its neighbours
            toks = set(tokenize(s))
            if len(toks) < 5:
                continue
            rel = len(toks & topic_toks) * 1.0 + sum(len(toks & st) for _, st in sub_toks) * 0.8
            rel += 1.5 if _DEFINITIONAL.search(s) else 0.0
            rel += 0.5 if re.search(r"\d", s) else 0.0
            rel += b["score"] * 2 - bi * 0.1
            scored_all.append((rel, s, b))
            if toks & core:  # the sentence must actually be about this topic, not merely retrieved alongside it
                scored.append((rel, s, b))
    if len({id(x[2]) for x in scored}) < min(n, 2) or len(scored) < n:  # tiny notes: don't starve the quiz
        scored = scored_all
    scored.sort(key=lambda x: -x[0])

    # Distractors come only from the retrieved text (ranked later by vocabulary/shape).
    pool: list[str] = []
    for b in blocks:
        for s in split_sentences(b["content"]):
            pool.extend(_candidate_terms(s, topic_toks))

    def label(s: str, b: dict) -> str:
        """Which syllabus subtopic does this sentence test? The section heading counts double."""
        sec, snt = set(tokenize(b["section"])), set(tokenize(s))
        best = max(sub_toks, key=lambda x: 2 * len(sec & x[1]) + len(snt & x[1]), default=("", set()))
        return best[0] if 2 * len(sec & best[1]) + len(snt & best[1]) else ""

    # Diversify: one question per section first (broad coverage = a better diagnosis), then fill with the best of the rest.
    picked, used_sections = [], set()
    for _, s, b in scored:
        if (b["section"] or b["id"]) in used_sections:
            continue
        picked.append((s, b, label(s, b)))
        used_sections.add(b["section"] or b["id"])
        if len(picked) == n:
            break
    for _, s, b in scored:
        if len(picked) == n:
            break
        if all(s != p[0] for p in picked):
            picked.append((s, b, label(s, b)))

    out = []
    for qi, (s, b, sub) in enumerate(picked):
        cands = _candidate_terms(s, topic_toks)
        # a bare subject ("The _____ was proposed...") is unanswerable without the surrounding text
        cands = [c for c in cands if not re.match(rf"^(?:The|A|An)\s+{re.escape(c)}\s+(?:was|is|are|were|has|have)\b", s)]
        if not cands:
            continue
        term = max(cands, key=lambda t: _term_score(t, s, freq.get(stem(t.lower()), 1), stem(t.lower()) in vocab))
        blanked = _cloze(s, term)
        in_stem = {stem(w.lower()) for w in _WORD.findall(s)}
        make_short = n >= 3 and qi == n - 1
        rng = random.Random(int(hashlib.md5((s + term).encode()).hexdigest(), 16))
        item = {
            "subtopic": sub or "General",
            "correct_answer": term,
            "explanation": f"Your notes say: “{s}”",
            "citation": b["citation"],
            "section": b["section"],
            "source_text": b["content"],
            "chunk_id": b["id"],
            "sentence": s,
        }
        if make_short:
            out.append({**item, "qtype": "short", "options": [], "question": f"Fill in the missing term from your notes: “{blanked}”"})
            continue
        is_num = bool(re.fullmatch(r"\d+(\.\d+)?", term))
        if is_num:
            distractors = _perturb_number(term, rng)[:3]
        else:
            others = [t for t in dict.fromkeys(pool)
                      if stem(t.lower()) != stem(term.lower()) and stem(t.lower()) not in in_stem and not re.fullmatch(r"\d+(\.\d+)?", t)]
            # prefer recurring domain vocabulary of similar length/shape: plausible wrong answers, not random words
            others.sort(key=lambda t: (t.lower().endswith("s") != term.lower().endswith("s"),  # same grammatical shape as the answer
                                       stem(t.lower()) not in vocab, len(t) < 7 and not t[0].isupper(), freq.get(stem(t.lower()), 1) < 2, abs(len(t) - len(term)),
                                       t[0].isupper() != term[0].isupper(), rng.random()))
            distractors = []
            for t in others:  # no near-duplicates (Prokaryotic / Prokaryotes) and nothing that could also be right
                key = t.lower()[:5]
                if key == term.lower()[:5] or any(key == d.lower()[:5] for d in distractors):
                    continue
                distractors.append(t)
                if len(distractors) == 3:
                    break
        if len(distractors) < 3:
            continue
        options = distractors + [term]
        rng.shuffle(options)
        out.append({**item, "qtype": "mcq", "options": options, "question": f"According to your notes, which term completes this statement? “{blanked}”"})
    return out


# =============================================================================== grading
def grade_short(response: str, correct: str) -> bool:
    resp = set(tokenize(response, keep_stop=True))
    want = [t for t in tokenize(correct, keep_stop=True)]
    if not resp or not want:
        return False
    return sum(1 for t in want if t in resp) / len(want) >= 0.6


def _where(it: dict) -> str:
    sec = f", “{it['section']}”" if it.get("section") else ""
    return f"{it['citation']}{sec}"


def mcq_feedback(it: dict, ok: bool) -> str:
    if ok:
        return f"Correct. {it['explanation']} (Source: {_where(it)})"
    given = it["response"].strip() or "no answer"
    return f"Not quite. You chose “{given}”, but the correct answer is “{it['correct_answer']}”. {it['explanation']} Re-read {_where(it)}."


def short_feedback(it: dict, ok: bool) -> str:
    if ok:
        return f"Correct, the key term is “{it['correct_answer']}”. {it['explanation']} (Source: {_where(it)})"
    given = it["response"].strip() or "no answer"
    return f"Not quite. You wrote “{given}”; the notes use “{it['correct_answer']}”. {it['explanation']} Re-read {_where(it)}."


def format_citations(citations: list[str]) -> str:
    """['a.pdf, Page 3', 'a.pdf, Page 4', 'b.txt, Page 1'] -> 'a.pdf (pages 3, 4), b.txt (page 1)'"""
    grouped: dict[str, list[str]] = {}
    for c in citations:
        name, _, page = c.rpartition(", Page ")
        grouped.setdefault(name or c, [])
        if page and page not in grouped[name or c]:
            grouped[name or c].append(page)
    parts = []
    for name, pages in grouped.items():
        parts.append(f"{name} ({'pages' if len(pages) > 1 else 'page'} {', '.join(pages)})" if pages else name)
    return ", ".join(parts)


# =============================================================================== diagnosis & tips
def reason_text(topic: str, correct: int, total: int, misses: list[dict]) -> str:
    if not misses:
        return f"Got {correct} of {total} right on {topic}. No gaps found in this attempt, so keep it fresh with a quick recap before the exam."
    subs = list(dict.fromkeys(m["subtopic"] for m in misses if m.get("subtopic") and m["subtopic"] != "General"))
    cites = list(dict.fromkeys(m["citation"] for m in misses))
    first = misses[0]
    fact = first.get("fact", "").replace("Your notes say: ", "").strip()
    focus = f", mainly in {' and '.join(subs[:2])}" if subs else ""
    key = f" Key point to relearn: {fact}" if fact else ""
    return f"Missed {len(misses)} of {total} questions on {topic}{focus}.{key} Review {format_citations(cites)}."


def tip_text(item: dict) -> str:
    src = item["sources"][0] if item.get("sources") else "your notes"
    if item["status"] == "Weak":
        return f"Re-read {src} slowly, close the book, write the key points from memory, then redo the questions you missed."
    if item["status"] == "Medium":
        return f"Skim {src} for the points you missed, then test yourself with a short quiz on this topic."
    if item["status"] == "Unassessed":
        return "Not tested yet. Take a diagnostic quiz on this topic so the plan can be targeted."
    return "Already solid. A 10-minute recap is enough to keep it fresh."


# =============================================================================== tutor
_ASK_FILLER = set(
    "explain describe define tell mean meaning works work give summarize summary summarise difference differences understand help topic basics basic simple simply please show example examples overview about".split()
)


def tutor_answer(question: str, blocks: list[dict]) -> dict:
    q = {t for t in tokenize(question) if t not in _ASK_FILLER}
    if not q:
        q = set(tokenize(question))
    sents = [(bi, si, s, b, set(tokenize(s))) for bi, b in enumerate(blocks) for si, s in enumerate(split_sentences(b["content"]))]
    n = max(len(sents), 1)
    df = {t: sum(1 for *_, toks in sents if t in toks) for t in q}
    weight = {t: math.log(1 + n / df[t]) if df[t] else 0.0 for t in q}  # rare words ("calvin") outweigh common ones ("cycle")
    total_w = sum(weight.values()) or 1.0
    scored = []
    for bi, si, s, b, toks in sents:
        if len(toks) < 3:
            continue
        overlap = sum(weight[t] for t in q & toks) / total_w
        if overlap:
            scored.append((overlap + (1 - bi * 0.05) * 0.02, bi, si, s, b))
    if not scored:
        return {"covered": False, "answer": "", "used": []}
    scored.sort(key=lambda x: -x[0])
    best = scored[0][0]
    threshold = 0.5 if len(q) <= 2 else 0.34
    if best < threshold:
        return {"covered": False, "answer": "", "used": []}
    # keep only sentences nearly as relevant as the best one, so a shared word like "cycle" can't drag in another chapter
    keep = [x for x in scored[:3] if x[0] >= 0.7 * best]
    top = sorted(keep, key=lambda x: (x[1], x[2]))  # keep reading order
    text = " ".join(s for *_, s, _ in top)
    return {"covered": True, "answer": f"Here is what your material says: {text}", "used": [b for *_, b in top]}
