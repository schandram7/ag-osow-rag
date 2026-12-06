"""Tests on a tiny made-up corpus, so they run without the real documents or any model."""
import json

from ag_osow_rag.answer import answer_extractive, answer_with_llm, quote_is_grounded
from ag_osow_rag.ingest import chunk_pages
from ag_osow_rag.retriever import Retriever, tokenize

PAGES = [
    (12, "Combine harvesters wider than twelve feet need an oversize transportation permit before "
         "using a state highway. Pilot cars are required when the load exceeds the width limit on "
         "two-lane roads. " * 3),
    (30, "Bridge load ratings limit overweight trucks hauling tomatoes during harvest season. "
         "Engineers flagged several timber bridges in the Central Valley as vulnerable. " * 3),
    (51, "Ramp geometry at interchanges can block long farm equipment. Tight loop ramps were "
         "identified as critical for oversize vehicles moving between fields and processing plants. " * 3),
]


def _retriever():
    return Retriever(chunk_pages("test_doc.txt", PAGES))


class FakeClient:
    def __init__(self, reply):
        self.reply = reply

    def chat(self, messages, **kw):
        return {"role": "assistant", "content": json.dumps(self.reply)}


def test_chunks_keep_page_numbers():
    chunks = chunk_pages("test_doc.txt", PAGES)
    assert {c.page for c in chunks} == {12, 30, 51}
    assert all(c.source == "test_doc.txt" for c in chunks)


def test_tokenizer_drops_stopwords_and_plurals():
    assert tokenize("The bridges were scored") == tokenize("bridge score")


def test_retrieval_finds_right_page():
    r = _retriever()
    assert r.search("Do combine harvesters need a permit?", k=1)[0][0].page == 12
    assert r.search("which bridges limit overweight trucks", k=1)[0][0].page == 30
    assert r.search("critical ramps for OS/OW farm vehicles", k=1)[0][0].page == 51


def test_unrelated_question_returns_nothing():
    assert _retriever().search("quantum chromodynamics", k=3) == []


def test_extractive_answer_cites_source():
    r = _retriever()
    out = answer_extractive("Are pilot cars required?", r.search("Are pilot cars required?", k=3))
    assert "Pilot cars are required" in out["answer"]
    assert out["citations"][0]["source"] == "test_doc.txt, p. 12"


def test_llm_answer_rejects_made_up_quotes():
    r = _retriever()
    hits = r.search("Do combine harvesters need a permit?", k=2)
    good = {"answer": "Yes, wide harvesters need an oversize permit [S1].",
            "quotes": [{"source": "S1", "quote": "need an oversize transportation permit before using a state highway"}]}
    bad = {"answer": "Permits cost 90 dollars [S1].",
           "quotes": [{"source": "S1", "quote": "permits cost 90 dollars for harvesters"}]}
    assert answer_with_llm("q", hits, client=FakeClient(good))["grounded"] is True
    out = answer_with_llm("q", hits, client=FakeClient(bad))
    assert out["grounded"] is False and out["rejected_quotes"]


def test_quote_check_needs_real_text():
    assert quote_is_grounded("Pilot cars are required", PAGES[0][1])
    assert not quote_is_grounded("cars", PAGES[0][1])
