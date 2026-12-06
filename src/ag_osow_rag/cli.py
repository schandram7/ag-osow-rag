"""Command line.

    python ask.py --build                                         # (re)build the search index from corpus/
    python ask.py "Which ramps are critical for OS/OW farm vehicles?"
    python ask.py "How many overweight permits were requested on I-5?"
    python ask.py "Which bridge has the highest risk priority number?"
    python ask.py "..." --mode llm                                # local model chooses the tools (needs LLM_MODEL)
"""
from __future__ import annotations

import argparse
from pathlib import Path

from .assistant import LLMAssistant, RuleAssistant
from .ingest import build_corpus, load_chunks
from .llm_client import ChatClient, llm_configured
from .retriever import Retriever

ROOT = Path(__file__).resolve().parents[2]
CORPUS, INDEX = ROOT / "corpus", ROOT / "index" / "chunks.jsonl"


def make_assistant(mode: str = "auto", dense: bool = False):
    if not INDEX.exists():
        build_corpus(CORPUS, INDEX)
    retriever = Retriever(load_chunks(INDEX), embedder=ChatClient() if dense else None)
    if mode == "llm" or (mode == "auto" and llm_configured()):
        return LLMAssistant(retriever)
    return RuleAssistant(retriever)


def main(argv=None):
    p = argparse.ArgumentParser(description="Ask about agricultural OS/OW truck movement in California.")
    p.add_argument("question", nargs="?")
    p.add_argument("--build", action="store_true", help="rebuild the index from corpus/")
    p.add_argument("--mode", choices=["auto", "llm", "rules"], default="auto")
    p.add_argument("--dense", action="store_true", help="add embedding search (needs an embedding model)")
    a = p.parse_args(argv)

    if a.build:
        print(f"Indexed {len(build_corpus(CORPUS, INDEX))} passages from {CORPUS}")
    if not a.question:
        return
    bot = make_assistant(a.mode, a.dense)
    res = bot.ask(a.question)
    print(f"\nQ: {a.question}\n\nA: {res['answer']}\n")
    print(f"[{bot.name} mode | tools used: {', '.join(res['tools']) or 'none'}]")
    for c in res["citations"]:
        mark = "verified" if c.get("verified") else "NOT VERIFIED"
        quote = f' "{c["quote"][:140]}"' if c.get("quote") else ""
        print(f"  - {c.get('source')} ({mark}){quote}")


if __name__ == "__main__":
    main()
