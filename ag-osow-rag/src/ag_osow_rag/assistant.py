"""The assistant: decides whether a question needs the documents, the permit data, or the risk model.

LLMAssistant   a local model chooses tools in a loop (search_documents, permit_counts, component_risk)
RuleAssistant  keyword routing, no model needed; answers with extracted sentences and exact numbers
"""
from __future__ import annotations

import json
import re

from .answer import answer_extractive, quote_is_grounded
from .llm_client import ChatClient, as_tool, tool_calls
from .retriever import Retriever
from .tools import component_risk, permit_counts

MAX_TURNS = 8

SYSTEM_PROMPT = """You help planners understand how agricultural oversize/overweight (OS/OW) vehicles move on
California roads, using a Caltrans research report (Task 4315), its evaluation-framework manual,
permit request data and the framework's risk model.
Tools:
- search_documents: passages from the report and manual. Use for policies, findings, methods, interviews.
- permit_counts: exact permit request counts by route for 2020-2024. Use for any "how many permits" or "busiest route" question.
- component_risk: Risk Priority Numbers (RPN) for the framework's ramps and bridges. Use for "most critical" questions.
Rules: numbers must come from tool results. When you use a passage, cite it as [S#] and quote a few words
exactly. If the tools do not answer the question, say "Not found in the provided documents or data."
Keep answers under 150 words."""

TOOLS = [
    as_tool("search_documents", "Search the report and manual. Returns numbered passages with citations.",
            {"type": "object", "properties": {"query": {"type": "string"},
                                              "k": {"type": "integer", "minimum": 1, "maximum": 8}},
             "required": ["query"]}),
    as_tool("permit_counts", "Oversize/overweight permit request counts by route.",
            {"type": "object", "properties": {
                "route": {"type": "string", "description": "e.g. I-5, SR-99, US-101; omit to rank routes"},
                "kind": {"type": "string", "enum": ["oversize", "overweight", "both"]},
                "top": {"type": "integer", "minimum": 1, "maximum": 30}}}),
    as_tool("component_risk", "Rank the framework's ramps and bridges by Risk Priority Number.",
            {"type": "object", "properties": {
                "component_type": {"type": "string", "enum": ["Bridge", "Ramp"]},
                "corridor": {"type": "string"}, "top": {"type": "integer", "minimum": 1, "maximum": 10}}}),
]


class _Toolbox:
    def __init__(self, retriever: Retriever):
        self.retriever, self.passages = retriever, []

    def search_documents(self, query: str, k: int = 5):
        hits = self.retriever.search(query, k=k)
        out = []
        for chunk, _ in hits:
            self.passages.append(chunk)
            out.append({"id": f"S{len(self.passages)}", "cite": chunk.cite(), "text": chunk.text})
        return out or {"result": "no matching passages"}

    def call(self, name: str, args: dict):
        fns = {"search_documents": self.search_documents, "permit_counts": permit_counts,
               "component_risk": component_risk}
        if name not in fns:
            return {"error": f"unknown tool {name}"}
        try:
            return fns[name](**args)
        except (TypeError, ValueError, KeyError) as e:
            return {"error": f"bad arguments for {name}: {e}"}


class LLMAssistant:
    name = "llm"

    def __init__(self, retriever: Retriever, client: ChatClient | None = None):
        self.retriever, self.client = retriever, client or ChatClient()

    def ask(self, question: str) -> dict:
        box = _Toolbox(self.retriever)
        messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": question}]
        used, answer = [], ""
        for _ in range(MAX_TURNS):
            msg = self.client.chat(messages, tools=TOOLS, max_tokens=1200)
            calls = tool_calls(msg)
            messages.append({"role": "assistant", "content": msg.get("content") or "",
                             **({"tool_calls": msg["tool_calls"]} if msg.get("tool_calls") else {})})
            if not calls:
                answer = (msg.get("content") or "").strip()
                break
            for call_id, name, args in calls:
                used.append(name)
                out = box.call(name, args)
                messages.append({"role": "tool", "tool_call_id": call_id,
                                 "content": json.dumps(out, default=str)[:12000]})
        return {"answer": answer or "Not found in the provided documents or data.", "tools": used,
                "citations": _check_citations(answer, box.passages)}


def _check_citations(answer: str, passages) -> list[dict]:
    """Every [S#] the answer cites must exist, and quoted words near it must appear in that passage."""
    out = []
    for m in re.finditer(r"\[S(\d+)\]", answer):
        i = int(m.group(1)) - 1
        ok = 0 <= i < len(passages)
        quotes = re.findall(r'"([^"]{12,})"', answer)
        grounded = ok and (not quotes or any(quote_is_grounded(q, passages[i].text) for q in quotes))
        out.append({"label": f"S{i + 1}", "source": passages[i].cite() if ok else None, "verified": grounded})
    return out


# ------------------------------------------------------------------ no-model fallback
_PERMIT = re.compile(r"\b(how many|number of|count|most|busiest|top|highest|rank)\b.*\bpermit|\bpermit\w*\b.*\b(how many|most|busiest|top|highest|count|rank)", re.I)
_RISK = re.compile(r"\b(rpn|risk priority|most critical|critical (bridge|ramp|component)|riskiest)\b", re.I)
_ROUTE = re.compile(r"\b(I|SR|US|Interstate|State Route)[\s-]?(\d{1,3})\b", re.I)


class RuleAssistant:
    name = "rules"

    def __init__(self, retriever: Retriever):
        self.retriever = retriever

    def ask(self, question: str) -> dict:
        route = _ROUTE.search(question)
        route = f"{route.group(1)} {route.group(2)}" if route else None
        if _RISK.search(question):
            kind = "Bridge" if re.search(r"bridge", question, re.I) else "Ramp" if re.search(r"ramp", question, re.I) else None
            res = component_risk(component_type=kind, corridor=route, top=5)
            lines = [f"{r['name']} ({r['type']}, {r['county']} County, {r['corridor']}): RPN {r['rpn']}"
                     for r in res["components"]]
            return {"answer": "Highest Risk Priority Numbers (" + res["method"] + "):\n- " + "\n- ".join(lines),
                    "tools": ["component_risk"], "citations": [{"source": "data/framework_components.csv", "verified": True}]}
        # the permit files count requests by route for the whole period; ramp-level, yearly and
        # monthly figures are tables in the report, so those questions go to document search
        if _PERMIT.search(question) and not re.search(r"\bramps?\b|\b20[12]\d\b|month|january|february|march|april|may|june|july|august|september|october|november|december", question, re.I):
            kind = "oversize" if re.search(r"oversize", question, re.I) and not re.search(r"overweight", question, re.I) \
                else "overweight" if re.search(r"overweight", question, re.I) and not re.search(r"oversize", question, re.I) else "both"
            res = permit_counts(route=route, kind=kind)
            if route:
                parts = ", ".join(f"{k}: {v:,}" for k, v in res["permit_requests"].items())
                text = f"{res['route']} had {res['total']:,} permit requests in {res['period']} ({parts})."
            else:
                text = f"Routes with the most permit requests, {res['period']}: " + "; ".join(
                    f"{r['route']} {r['permit_requests']:,}" for r in res["top_routes"][:5]) + "."
            return {"answer": text, "tools": ["permit_counts"],
                    "citations": [{"source": f"data/{k}_permits.csv", "verified": True}
                                  for k in (["oversize", "overweight"] if kind == "both" else [kind])]}
        hits = self.retriever.search(question, k=5)
        res = answer_extractive(question, hits, idf=self.retriever.bm25.idf)
        return {"answer": res["answer"], "tools": ["search_documents"],
                "citations": [{"source": c["source"], "quote": c["quote"], "verified": True} for c in res["citations"]]}
