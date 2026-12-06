"""Answer a question from retrieved chunks, with citations that are checked against the source."""
from __future__ import annotations

import json
import re

from .ingest import Chunk
from .llm_client import ChatClient

SYSTEM_PROMPT = """You answer questions about moving agricultural oversize/overweight (OS/OW) vehicles
on California roads, using ONLY the numbered sources provided.
Rules:
- Every claim must cite a source like [S2] and include a short quote copied word for word from it.
- If the sources do not contain the answer, say exactly: "Not found in the provided documents."
- Never use outside knowledge, never invent numbers, weights, routes or rules.
Reply as JSON: {"answer": "<2-5 sentences with [S#] citations>",
                "quotes": [{"source": "S#", "quote": "<exact words from that source>"}]}"""


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def quote_is_grounded(quote: str, chunk_text: str) -> bool:
    q = _norm(quote).strip(" .\"'")
    return len(q) >= 12 and q in _norm(chunk_text)


def format_sources(hits: list[tuple[Chunk, float]]) -> str:
    return "\n\n".join(f"[S{i + 1}] ({c.cite()})\n{c.text}" for i, (c, _) in enumerate(hits))


def answer_with_llm(question: str, hits: list[tuple[Chunk, float]], client: ChatClient | None = None) -> dict:
    if not hits:
        return {"answer": "Not found in the provided documents.", "citations": [], "grounded": True}
    client = client or ChatClient()
    msg = client.chat([{"role": "system", "content": SYSTEM_PROMPT},
                       {"role": "user", "content": f"SOURCES:\n{format_sources(hits)}\n\nQUESTION: {question}"}],
                      max_tokens=900)
    text = msg.get("content") or ""
    start, end = text.find("{"), text.rfind("}")
    try:
        data = json.loads(text[start:end + 1]) if start >= 0 else {}
    except json.JSONDecodeError:
        data = {}
    answer = data.get("answer", text.strip())
    by_label = {f"S{i + 1}": c for i, (c, _) in enumerate(hits)}
    citations, ungrounded = [], []
    for q in data.get("quotes", []):
        chunk = by_label.get(str(q.get("source", "")).strip("[]"))
        if chunk and quote_is_grounded(q.get("quote", ""), chunk.text):
            citations.append({"source": chunk.cite(), "quote": q["quote"]})
        else:
            ungrounded.append(q)
    grounded = bool(citations) and not ungrounded or answer.startswith("Not found")
    if not grounded:
        answer += "\n\n[Warning: one or more quotes could not be verified against the sources.]"
    return {"answer": answer, "citations": citations, "grounded": grounded, "rejected_quotes": ungrounded}


def answer_extractive(question: str, hits: list[tuple[Chunk, float]], n_sentences: int = 3,
                      idf: dict[str, float] | None = None) -> dict:
    """No-model fallback: return the sentences from the top passages that best match the question.

    A sentence scores the summed rarity (IDF) of the question words it contains, so a rare word
    like "Iowa" counts for more than a common one like "road". Figure and table captions rank last.
    """
    from .retriever import expand, tokenize
    q = set(expand(tokenize(question)))
    idf = idf or {}
    scored = []
    for rank, (chunk, _) in enumerate(hits):
        for sent in re.split(r"(?<=[.!?])\s+", chunk.text):
            words = set(tokenize(sent))
            score = sum(idf.get(t, 1.0) for t in q & words)
            if score and len(sent.split()) >= 6:
                caption = bool(re.match(r"^(Figure|Table|Fig\.)\s*\d", sent))
                scored.append((score * (0.3 if caption else 1.0) - 0.01 * rank, sent.strip(), chunk))
    scored.sort(key=lambda t: -t[0])
    picked, seen = [], set()
    for item in scored:
        if item[1] not in seen:
            picked.append(item)
            seen.add(item[1])
        if len(picked) == n_sentences:
            break
    if not picked:
        return {"answer": "Not found in the provided documents.", "citations": [], "grounded": True}
    return {"answer": " ".join(s for _, s, _ in picked),
            "citations": [{"source": c.cite(), "quote": s} for _, s, c in picked], "grounded": True}
