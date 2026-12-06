#!/usr/bin/env python3
"""Measure the assistant on hand-labeled questions (eval/questions.json).

Retrieval: for each question we know which document section holds the answer.
  recall@k  share of questions whose answer passage is in the top k results
  MRR       mean reciprocal rank: 1 if the right passage is first, 1/2 if second, and so on
Routing: share of data questions sent to the right tool by the no-model assistant.

    python evaluate.py
    python evaluate.py --dense      # add embedding search (needs an embedding model)
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "src"))
from ag_osow_rag.assistant import RuleAssistant  # noqa: E402
from ag_osow_rag.ingest import build_corpus, load_chunks  # noqa: E402
from ag_osow_rag.llm_client import ChatClient  # noqa: E402
from ag_osow_rag.retriever import Retriever  # noqa: E402


def _matches(chunk, q):
    if chunk.source != q["source"] or not chunk.section.lower().startswith(q["section"].lower()):
        return False
    return q.get("must_contain", "").lower() in chunk.text.lower()


def evaluate_retrieval(retriever, questions, ks=(1, 3, 5), verbose=True):
    hits_at, rr = {k: 0 for k in ks}, 0.0
    for q in questions:
        results = retriever.search(q["question"], k=max(ks))
        rank = next((i + 1 for i, (c, _) in enumerate(results) if _matches(c, q)), None)
        for k in ks:
            hits_at[k] += rank is not None and rank <= k
        rr += 1 / rank if rank else 0.0
        if verbose:
            print(f"{'ok  ' if rank else 'MISS'} rank={rank or '-'}  {q['question'][:70]}")
    n = len(questions)
    return {**{f"recall@{k}": round(hits_at[k] / n, 3) for k in ks}, "MRR": round(rr / n, 3), "questions": n}


def evaluate_routing(assistant, items, verbose=True):
    right = 0
    for it in items:
        got = assistant.ask(it["question"])["tools"][0]
        right += got == it["tool"]
        if verbose and got != it["tool"]:
            print(f"ROUTING MISS: {it['question']} -> {got} (expected {it['tool']})")
    return {"routing_accuracy": round(right / len(items), 3), "questions": len(items)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dense", action="store_true")
    a = ap.parse_args()
    index = ROOT / "index" / "chunks.jsonl"
    if not index.exists():
        build_corpus(ROOT / "corpus", index)
    data = json.loads((ROOT / "eval" / "questions.json").read_text())
    retriever = Retriever(load_chunks(index), embedder=ChatClient() if a.dense else None)
    print(json.dumps({"retrieval": evaluate_retrieval(retriever, data["questions"]),
                      "routing": evaluate_routing(RuleAssistant(retriever), data["routing"])}, indent=2))
