"""Structured-data tools: permit counts by route, and the FMEA risk calculation from the Excel framework.

Numbers like "how many permits on I-5?" or "which bridge is most critical?" should come from the
data, not from a language model reading text. These functions compute them exactly.
"""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data"
OCCURRENCE = 5             # the framework assumes a default occurrence score of 5
PERMIT_PERIOD = "2020-2024"   # Caltrans permit requests for oversize/overweight farm vehicles
ATTRS = ["safety", "physical_condition", "reliability", "multimodal", "economic"]


# ------------------------------------------------------------------ permits
def route_key(route: str) -> str:
    """'I 5', 'I-5', 'I5' and 'Interstate 5' all become 'I5'; 'SR 99' and 'State Route 99' become 'SR99'."""
    r = route.upper().strip()
    r = re.sub(r"^INTERSTATE\s*", "I", r)
    r = re.sub(r"^(STATE ROUTE|STATE HIGHWAY|CA|SR)\s*-?\s*", "SR", r)
    r = re.sub(r"^(US HIGHWAY|U\.S\.|US)\s*-?\s*", "US", r)
    return re.sub(r"[\s\-]+", "", r)


def display(route_k: str) -> str:
    m = re.match(r"^(I|SR|US)(\d+\w*)$", route_k)
    return f"{m.group(1)}-{m.group(2)}" if m else route_k


def _load_permits(kind: str) -> dict[str, int]:
    out: dict[str, int] = {}
    with open(DATA / f"{kind}_permits.csv", newline="") as f:
        for row in csv.DictReader(f):
            k = route_key(row["route"])
            out[k] = out.get(k, 0) + int(row["permit_requests"])
    return out


def permit_counts(route: str | None = None, kind: str = "both", top: int = 10) -> dict:
    """Permit requests by route. kind = 'oversize', 'overweight' or 'both'."""
    kinds = ["oversize", "overweight"] if kind == "both" else [kind]
    tables = {k: _load_permits(k) for k in kinds}
    totals = {k: sum(t.values()) for k, t in tables.items()}
    if route:
        rk = route_key(route)
        by_kind = {k: t.get(rk, 0) for k, t in tables.items()}
        return {"route": display(rk), "period": PERMIT_PERIOD, "permit_requests": by_kind, "total": sum(by_kind.values()),
                "share_of_all": {k: round(by_kind[k] / totals[k], 3) if totals[k] else 0 for k in kinds}}
    merged: dict[str, int] = {}
    for t in tables.values():
        for rk, n in t.items():
            merged[rk] = merged.get(rk, 0) + n
    ranked = sorted(merged.items(), key=lambda kv: -kv[1])[:top]
    return {"kind": kind, "period": PERMIT_PERIOD, "total_requests": sum(totals.values()),
            "top_routes": [{"route": display(rk), "permit_requests": n} for rk, n in ranked]}


# ------------------------------------------------------------------ FMEA risk (port of the Excel framework)
@dataclass
class Component:
    component_id: str
    name: str
    type: str                 # "Bridge" or "Ramp"
    county: str
    corridor: str
    ag_truck_volume: float
    year_built: float | None = None
    current_year: float | None = None
    permit_requests: float | None = None


def _num(s):
    return float(s) if str(s).strip() not in ("", "None") else None


def load_framework() -> tuple[dict[str, int], list[Component]]:
    with open(DATA / "framework_corridors.csv", newline="") as f:
        yes = {r["corridor"]: sum(r[a].strip().lower() == "yes" for a in ATTRS) for r in csv.DictReader(f)}
    comps = []
    with open(DATA / "framework_components.csv", newline="") as f:
        for r in csv.DictReader(f):
            comps.append(Component(r["component_id"], r["name"], r["type"], r["county"], r["corridor"],
                                   float(r["ag_truck_volume"]), _num(r["year_built"]),
                                   _num(r["current_year"]), _num(r["permit_requests"])))
    return yes, comps


def _scale(x, lo, hi):
    """Map x linearly onto 1..10, as the spreadsheet does: 1 + 9 (x - min) / (max - min)."""
    return 1 + 9 * (x - lo) / (hi - lo) if hi != lo else 1.0


def compute_rpn(corridor_yes: dict[str, int], comps: list[Component]) -> list[dict]:
    """Risk Priority Number = Occurrence x Detectability x Severity for every component.

    Detectability: bridges by age, ramps by permit requests, each scaled 1-10 within its type.
    Severity: ag truck volume scaled 1-10 across all components, halved when the corridor
    meets all five performance attributes (it is in better shape, so a failure there is less severe).
    """
    ages = [c.current_year - c.year_built for c in comps if c.type == "Bridge"]
    permits = [c.permit_requests for c in comps if c.type == "Ramp"]
    vols = [c.ag_truck_volume for c in comps]
    rows = []
    for c in comps:
        if c.type == "Bridge":
            d = _scale(c.current_year - c.year_built, min(ages), max(ages))
        else:
            d = _scale(c.permit_requests, min(permits), max(permits))
        weight = 1.0 if corridor_yes.get(c.corridor, 0) < 5 else 0.5
        s = _scale(c.ag_truck_volume, min(vols), max(vols)) * weight
        rows.append({"component_id": c.component_id, "name": c.name, "type": c.type, "county": c.county,
                     "corridor": c.corridor, "occurrence": OCCURRENCE, "detectability": round(d, 2),
                     "severity": round(s, 2), "rpn": round(OCCURRENCE * d * s, 1)})
    top = max(r["rpn"] for r in rows)
    for r in rows:
        r["critical"] = r["rpn"] == top
    return sorted(rows, key=lambda r: -r["rpn"])


def component_risk(component_type: str | None = None, corridor: str | None = None, top: int = 10) -> dict:
    """Rank the framework's ramps and bridges by RPN, optionally filtered by type or corridor."""
    yes, comps = load_framework()
    rows = compute_rpn(yes, comps)
    if component_type:
        rows = [r for r in rows if r["type"].lower() == component_type.lower().rstrip("s")]
    if corridor:
        rows = [r for r in rows if route_key(r["corridor"]) == route_key(corridor)]
    return {"method": "RPN = Occurrence (5) x Detectability x Severity, from the project's Excel framework",
            "components": rows[:top]}
