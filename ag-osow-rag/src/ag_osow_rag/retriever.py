"""Find the chunks most relevant to a question.

BM25 keyword search runs everywhere with no model. If an embedding model is available,
dense (meaning-based) search is added and the two rankings are merged with
reciprocal rank fusion.
"""
from __future__ import annotations

import math
import re
from collections import Counter

from .ingest import Chunk

STOPWORDS = set("""a an and are as at be by can could do does for from had has have how i if in into is it
its may might must no not of on or our should so such than that the their them then there these they
this those to up was we were what when where which while who will with would you your""".split())

def stem(w: str) -> str:
    """Very light stemming so 'bridges'/'bridge', 'scored'/'score', 'designated'/'designate' match."""
    if len(w) > 4 and not w[0].isdigit():
        for suf in ("ing", "ed", "es", "s", "e"):
            if w.endswith(suf) and len(w) - len(suf) >= 3:
                return w[:-len(suf)]
    return w


# Domain words that mean the same thing in permit documents
_SYN = {
    "osow": ["oversize", "overweight"], "os": ["oversize"], "ow": ["overweight"],
    "harvester": ["combine", "implement"], "farm": ["agricultural"], "ag": ["agricultural", "farm"],
    "fmea": ["fema"], "rpn": ["risk", "priority"],
}
SYNONYMS = {stem(k): [stem(v) for v in vs] for k, vs in _SYN.items()}


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+(?:[-.][a-z0-9]+)*", text.lower())
    return [stem(w) for w in words if w not in STOPWORDS]


def expand(tokens: list[str]) -> list[str]:
    out = list(tokens)
    for t in tokens:
        out += SYNONYMS.get(t, [])
    return out


class BM25:
    """Okapi BM25: rewards chunks that contain the question's rarer words, adjusted for chunk length."""

    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75):
        self.chunks, self.k1, self.b = chunks, k1, b
        # the section title is indexed with the text, so a passage under "Critical Ramps" matches "critical ramps"
        self.docs = [Counter(tokenize(f"{getattr(c, 'section', '')} {c.text}")) for c in chunks]
        self.lengths = [sum(d.values()) for d in self.docs]
        self.avg_len = sum(self.lengths) / max(len(self.lengths), 1)
        df = Counter(t for d in self.docs for t in d)
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def scores(self, query: str) -> list[float]:
        q = expand(tokenize(query))
        out = []
        for d, length in zip(self.docs, self.lengths):
            s = 0.0
            for t in q:
                tf = d.get(t, 0)
                if tf:
                    s += self.idf[t] * tf * (self.k1 + 1) / (tf + self.k1 * (1 - self.b + self.b * length / self.avg_len))
            out.append(s)
        return out


class Retriever:
    def __init__(self, chunks: list[Chunk], embedder=None):
        self.chunks = chunks
        self.bm25 = BM25(chunks)
        self.embedder = embedder
        self.vectors = None
        if embedder is not None:
            self.vectors = []
            for i in range(0, len(chunks), 32):
                self.vectors += embedder.embed([c.text for c in chunks[i:i + 32]])

    def search(self, query: str, k: int = 5) -> list[tuple[Chunk, float]]:
        kw = self.bm25.scores(query)
        if self.vectors is None:
            order = sorted(range(len(kw)), key=lambda i: -kw[i])
            return [(self.chunks[i], kw[i]) for i in order[:k] if kw[i] > 0]
        qv = self.embedder.embed([query])[0]
        dense = [_cosine(qv, v) for v in self.vectors]
        fused = _rrf([sorted(range(len(kw)), key=lambda i: -kw[i]),
                      sorted(range(len(dense)), key=lambda i: -dense[i])])
        order = sorted(fused, key=lambda i: -fused[i])
        return [(self.chunks[i], fused[i]) for i in order[:k]]


def _cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


def _rrf(rankings: list[list[int]], k: int = 60) -> dict[int, float]:
    """Reciprocal rank fusion: an item ranked high by either method rises to the top."""
    out: dict[int, float] = {}
    for ranking in rankings:
        for rank, i in enumerate(ranking):
            out[i] = out.get(i, 0.0) + 1.0 / (k + rank + 1)
    return out
