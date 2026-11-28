"""Document ingestion: extract text page-by-page, detect section headings, cut overlapping chunks.

Every chunk carries {filename, doc_type, page, section} so that any later citation can say
exactly where a sentence came from ("Biology_Notes.pdf, Page 3, Photosynthesis").
"""
from __future__ import annotations

import re
from pathlib import Path

import pymupdf  # PyMuPDF

CHUNK_MIN = 500
CHUNK_MAX = 800
OVERLAP = 120

_HEADING_NUM = re.compile(r"^(\d+(\.\d+)*[.)]?|[IVX]+\.|Chapter\s+\d+[:.]?|Unit\s+\d+[:.]?|Section\s+\d+[:.]?)\s+\S")


def read_pages(path: Path) -> list[str]:
    """Return a list of page texts. PDFs are split by real pages; .txt/.md are split into ~3000-char 'pages'
    (or on form-feed characters) so page citations still work."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        with pymupdf.open(path) as doc:
            return [page.get_text("text") for page in doc]
    raw = path.read_text(encoding="utf-8", errors="ignore")
    if "\f" in raw:
        return raw.split("\f")
    pages, cur = [], ""
    for para in re.split(r"\n\s*\n", raw):
        if cur and len(cur) + len(para) > 3000:
            pages.append(cur)
            cur = ""
        cur += para + "\n\n"
    if cur.strip():
        pages.append(cur)
    return pages or [raw]


def is_heading(line: str) -> bool:
    s = line.strip()
    if not s or len(s) > 80 or s.endswith((".", ",", ";", "?")) and not _HEADING_NUM.match(s):
        return False
    if len(s.split()) > 11:
        return False
    if _HEADING_NUM.match(s):
        return True
    if s.startswith("#"):
        return True
    letters = [c for c in s if c.isalpha()]
    if letters and all(c.isupper() for c in letters) and len(letters) > 3:
        return True
    # Title Case short line with no sentence punctuation
    words = s.split()
    if 1 <= len(words) <= 8 and sum(w[0].isupper() for w in words if w[0].isalpha()) >= max(1, len(words) - 2):
        return not s.endswith((".", ",", ";"))
    return False


def clean_heading(line: str) -> str:
    return re.sub(r"^#+\s*", "", line.strip()).strip(" :")


def _split_with_overlap(text: str) -> list[str]:
    """Greedy 500-800 char windows that end on sentence/word boundaries, with ~120 char overlap."""
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\s*\n\s*", " ", text).strip()
    if len(text) <= CHUNK_MAX:
        return [text] if text else []
    chunks, start = [], 0
    while start < len(text):
        end = min(start + CHUNK_MAX, len(text))
        if end < len(text):
            window = text[start + CHUNK_MIN : end]
            cut = max(window.rfind(". "), window.rfind("? "), window.rfind("! "))
            if cut != -1:
                end = start + CHUNK_MIN + cut + 1
            else:
                sp = text.rfind(" ", start + CHUNK_MIN, end)
                end = sp if sp != -1 else end
        chunks.append(text[start:end].strip())
        if end >= len(text):
            break
        nxt = end - OVERLAP
        sp = text.find(" ", nxt)  # start the overlap on a word boundary
        start = sp + 1 if 0 <= sp < end else end
    # fold a tiny tail into the previous chunk
    if len(chunks) > 1 and len(chunks[-1]) < 150:
        tail = chunks.pop()
        chunks[-1] = (chunks[-1] + " " + tail)[: CHUNK_MAX + 150]
    return [c for c in chunks if c]


def extract_chunks_with_metadata(path: Path, filename: str, doc_type: str) -> tuple[list[dict], int, str]:
    """Returns (chunks, n_pages, raw_text). raw_text keeps line breaks (needed for syllabus/past papers)."""
    pages = read_pages(path)
    chunks: list[dict] = []
    raw_parts: list[str] = []
    current_heading = ""
    idx = 0

    for page_no, page_text in enumerate(pages, start=1):
        page_text = page_text.strip()
        if not page_text:
            continue
        raw_parts.append(page_text)

        # Walk the page by lines, splitting into (heading, body) blocks so chunks never straddle sections.
        blocks: list[tuple[str, list[str]]] = [(current_heading, [])]
        for line in page_text.splitlines():
            if is_heading(line) and doc_type == "Study Material":
                current_heading = clean_heading(line)
                blocks.append((current_heading, []))
            else:
                blocks[-1][1].append(line)

        for heading, lines in blocks:
            body = "\n".join(lines).strip()
            if len(body) < 40:
                continue
            for piece in _split_with_overlap(body):
                chunks.append(
                    {
                        "text": piece,
                        "metadata": {
                            "filename": filename,
                            "doc_type": doc_type,
                            "page": page_no,
                            "section": heading,
                            "idx": idx,
                        },
                    }
                )
                idx += 1

    return chunks, len(pages), "\n\n".join(raw_parts)
