"""Tiny, dependency-free text helpers shared by ingestion, retrieval and the offline engine."""
import re

STOPWORDS = set(
    """a an the and or but if then else of to in on at by for with from into onto over under about as is are was were be been
    being am do does did doing have has had having it its this that these those there here which who whom whose what when where
    why how not no nor so than too very can could should would may might must will shall i you he she we they them his her our
    their your my me us also such each other more most some any all both few many much only own same just via per between
    during before after above below up down out off again further once because while until against through""".split()
)

SENT_SPLIT = re.compile(r'(?<=[.!?])\s+(?=[A-Z0-9"“(\[])')
_TOKEN = re.compile(r"[a-z0-9]+")


def split_sentences(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", text).strip()
    return [s.strip() for s in SENT_SPLIT.split(text) if s.strip()]


def stem(word: str) -> str:
    """Light suffix stripping so enzymes/enzyme, fixes/fix, inhibitor/inhibition land on the same token."""
    w = word
    if len(w) <= 3:
        return w
    for suf in ("ations", "ation", "ings", "ing", "ions", "ion", "ors", "or"):
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            return w[: -len(suf)]
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith(("xes", "ches", "shes", "sses", "zes")):
        return w[:-2]
    for suf in ("ed", "ly"):
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            return w[: -len(suf)]
    if w.endswith("es") and len(w) > 5:
        return w[:-1]
    if w.endswith("s") and not w.endswith(("ss", "us", "is")):
        return w[:-1]
    return w


def tokenize(text: str, keep_stop: bool = False) -> list[str]:
    toks = _TOKEN.findall(text.lower())
    if not keep_stop:
        toks = [t for t in toks if t not in STOPWORDS and len(t) > 1]
    return [stem(t) for t in toks]
