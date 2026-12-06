#!/usr/bin/env python3
"""Copy the project's spreadsheets into plain CSV files the assistant can read.

    python scripts/prepare_data.py <oversize.xlsx> <overweight.xlsx> <framework.xlsx>
"""
import csv
import sys
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
ATTRS = ["safety", "physical_condition", "reliability", "multimodal", "economic"]


def permits(xlsx, out):
    ws = openpyxl.load_workbook(xlsx, read_only=True, data_only=True).worksheets[0]
    rows = [r for r in ws.iter_rows(min_row=2, values_only=True) if r[0] and r[1] is not None]
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["route", "permit_requests"])
        for route, n in rows:
            w.writerow([str(route).strip(), int(n)])
    print(f"{out.name}: {len(rows)} routes")


def framework(xlsx):
    ws = openpyxl.load_workbook(xlsx, data_only=True)["Input"]
    with open(ROOT / "data" / "framework_corridors.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["corridor", *ATTRS])
        for r in range(7, 17):
            name = ws[f"H{r}"].value
            if name:
                w.writerow([name, *[str(ws[f"{c}{r}"].value or "").strip() for c in "IJKLM"]])
    cols = {"component_id": "D", "name": "E", "type": "F", "county": "G", "corridor": "H",
            "year_built": "I", "current_year": "J", "condition": "K", "ag_truck_volume": "L",
            "permit_requests": "M"}
    with open(ROOT / "data" / "framework_components.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(list(cols))
        for r in range(23, 33):
            if ws[f"E{r}"].value:
                w.writerow([("" if ws[f"{c}{r}"].value is None else str(ws[f"{c}{r}"].value).strip()) for c in cols.values()])
    print("framework_corridors.csv, framework_components.csv written")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    (ROOT / "data").mkdir(exist_ok=True)
    permits(sys.argv[1], ROOT / "data" / "oversize_permits.csv")
    permits(sys.argv[2], ROOT / "data" / "overweight_permits.csv")
    framework(sys.argv[3])
