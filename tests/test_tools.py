"""The data tools must reproduce the project's spreadsheet exactly."""
import json
from pathlib import Path

from ag_osow_rag.assistant import LLMAssistant, RuleAssistant
from ag_osow_rag.ingest import chunk_pages
from ag_osow_rag.retriever import Retriever
from ag_osow_rag.tools import component_risk, permit_counts, route_key

# Risk Priority Numbers as computed by the Excel framework (Results and Output sheet)
EXCEL_RPN = {"1": 50.0, "2": 44.82, "3": 100.0, "4": 22.35, "5": 11.40,
             "6": 442.71, "7": 88.19, "8": 83.75, "9": 35.65, "10": 42.03}


def test_rpn_matches_excel_framework():
    rows = {r["component_id"]: r for r in component_risk()["components"]}
    for cid, rpn in EXCEL_RPN.items():
        assert abs(rows[cid]["rpn"] - rpn) < 0.1, cid
    assert [r["component_id"] for r in rows.values() if r["critical"]] == ["6"]   # Bridge ID 1209


def test_risk_filters():
    bridges = component_risk(component_type="Bridge")["components"]
    assert bridges and all(r["type"] == "Bridge" for r in bridges)
    assert all(r["corridor"] == "I-5" for r in component_risk(corridor="Interstate 5")["components"])


def test_route_names_normalize():
    assert route_key("I 5") == route_key("I-5") == route_key("Interstate 5") == "I5"
    assert route_key("SR 99") == route_key("State Route 99") == "SR99"
    assert route_key("US 101") == route_key("US-101") == "US101"


def test_permit_counts():
    top = permit_counts(top=3)["top_routes"]
    assert top[0]["route"] == "I-5"
    one = permit_counts("I-5", kind="oversize")
    assert one["permit_requests"]["oversize"] == 436


def _bot():
    pages = [(73, "Detectability measures how easily failures can be identified upon their first occurrence. " * 5)]
    return Retriever(chunk_pages("doc.txt", pages))


def test_rule_routing():
    bot = RuleAssistant(_bot())
    assert bot.ask("How many permits did I-5 get?")["tools"] == ["permit_counts"]
    assert bot.ask("Which bridge has the highest RPN?")["tools"] == ["component_risk"]
    assert bot.ask("Which ramp had the most permits in 2021?")["tools"] == ["search_documents"]
    assert bot.ask("What is detectability?")["tools"] == ["search_documents"]


class FakeClient:
    def __init__(self, turns):
        self.turns = list(turns)

    def chat(self, messages, **kw):
        return self.turns.pop(0)


def _call(name, args):
    return {"role": "assistant", "content": "",
            "tool_calls": [{"id": "c1", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]}


def test_llm_assistant_loop_and_citation_check():
    client = FakeClient([
        _call("search_documents", {"query": "detectability"}),
        {"role": "assistant", "content": 'Detectability is about "how easily failures can be identified" [S1].'},
    ])
    res = LLMAssistant(_bot(), client=client).ask("What is detectability?")
    assert res["tools"] == ["search_documents"]
    assert res["citations"][0]["verified"] is True

    client = FakeClient([
        _call("search_documents", {"query": "detectability"}),
        {"role": "assistant", "content": 'It is "scored by a team of inspectors weekly" [S1].'},
    ])
    res = LLMAssistant(_bot(), client=client).ask("What is detectability?")
    assert res["citations"][0]["verified"] is False


def test_index_cites_sections():
    from ag_osow_rag.ingest import chunk_sections
    md = "# Intro\n\n" + "word " * 40 + "\n\n## Severity (S)\n\n" + "Severity reflects the impact of failure. " * 10
    chunks = chunk_sections("r.md", md, {"intro": 3, "severity s": 74})
    sev = [c for c in chunks if c.section == "Severity (S)"]
    assert sev and sev[0].page == 74 and 'p. 74' in sev[0].cite()
