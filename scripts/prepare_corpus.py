#!/usr/bin/env python3
"""Convert the project's Word documents into clean, section-tagged text for the search index.

    python scripts/prepare_corpus.py <report.docx> <manual.docx>

Writes corpus/task4315_report.md and corpus/framework_manual.md, plus a .pages.json file for each,
mapping section titles to the page numbers listed in the document's table of contents.
Needs pandoc (https://pandoc.org).
"""
import html
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = [
    ("task4315_report", "Task 4315 Final Report: Impacts of Changing Agriculture Supply Chains on California Roads and Bridges (Caltrans, 2025)"),
    ("framework_manual", "Manual: Evaluation Framework to Identify California's Critical Ag-related Network Components"),
]


def _plain(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", s)                 # any leftover HTML tag
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)  # [text](link) -> text
    s = s.replace("\\", "")
    s = re.sub(r"[*_]{1,3}", "", s)                 # bold / italic markers
    return html.unescape(re.sub(r"[ \t]+", " ", s)).strip()


def _tables_to_text(md: str) -> str:
    """Turn HTML tables (from merged Word cells) into one line per row: cell | cell | cell."""
    def row(m):
        cells = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", m.group(0), flags=re.S)
        return " | ".join(_plain(c) for c in cells) + "\n"
    md = re.sub(r"<tr[^>]*>.*?</tr>", row, md, flags=re.S)
    return re.sub(r"</?(table|thead|tbody|colgroup|col)[^>]*>", "", md)


def _norm_title(s: str) -> str:
    s = re.sub(r"^[A-Z]\.\s+", "", _plain(s))
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def convert(docx: Path, stem: str, title: str, promote_numbered: bool = False):
    md = subprocess.run(["pandoc", str(docx), "-t", "gfm", "--wrap=none"],
                        capture_output=True, text=True, check=True).stdout
    md = re.sub(r"<img[^>]*>", "", md)
    md = re.sub(r"<!--.*?-->", "", md, flags=re.S)
    md = _tables_to_text(md)

    lines, pages, out, in_toc = md.splitlines(), {}, [], False
    for line in lines:
        if re.match(r"^#\s+\**\s*\*?(table of )?contents", line, re.I):
            in_toc = True
            continue
        if in_toc:
            m = re.match(r"^\[(.+?)\s+\[(\d+)\]\(#", line)
            if m:
                pages[_norm_title(m.group(1))] = int(m.group(2))
                continue
            if line.startswith("#") or (line.strip() and not line.startswith("[")):
                in_toc = False
            else:
                continue
        if line.startswith("#"):
            level = len(line) - len(line.lstrip("#"))
            text = _plain(line.lstrip("#"))
            if text:
                out.append("#" * level + " " + text)
            continue
        if re.match(r"^\|?[\s|:-]+\|?$", line):          # table separator row |---|---|
            continue
        text = _plain(re.sub(r"\[\^\d+\]|↩︎", "", line))          # drop footnote markers like [^2] and ↩︎
        text = re.sub(r"^(\d+\.|-)\s+", r"\1 ", text)
        if text and promote_numbered:
            # Documents without Word headings: a numbered item that starts with a
            # table-of-contents title begins a new section.
            m = re.match(r"^\d+\.\s+(.*)$", text)
            if m:
                key = _norm_title(m.group(1))
                hit = next((t for t in pages if key.startswith(t)), None)
                if hit:
                    out.append("## " + m.group(1).split(" - ")[0].split(" \u2013")[0].strip())
        if text:
            out.append(text)

    body = f"<!-- source: {title} -->\n\n" + "\n\n".join(out) + "\n"
    (ROOT / "corpus" / f"{stem}.md").write_text(body)
    (ROOT / "corpus" / f"{stem}.pages.json").write_text(json.dumps(pages, indent=1))
    print(f"{stem}: {len(body.split()):,} words, {len(pages)} table-of-contents entries")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    (ROOT / "corpus").mkdir(exist_ok=True)
    for path, (stem, title) in zip(sys.argv[1:], DOCS):
        convert(Path(path), stem, title, promote_numbered=(stem == "framework_manual"))
