"""Turn source documents into overlapping chunks tagged with their section and page.

Supported inputs in corpus/:
  *.md   section-tagged text made by scripts/prepare_corpus.py (headings start with #).
         A matching *.pages.json gives each section's start page from the table of contents;
         pages inside a long section are estimated from the position of the text.
  *.pdf  one page at a time, exact page numbers.
  *.txt  plain text; a form feed starts a new page.

Every chunk keeps where it came from, so each answer can cite it.
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

CHUNK_WORDS = 180      # about one long paragraph
OVERLAP_WORDS = 40     # shared words between neighbouring chunks, so no sentence loses its context
MIN_WORDS = 25         # skip fragments shorter than this


@dataclass
class Chunk:
    chunk_id: str
    source: str
    page: int
    text: str
    section: str = ""

    def cite(self) -> str:
        where = f'"{self.section}", ' if self.section else ""
        return f"{self.source}, {where}p. {self.page}"


def _clean(text: str) -> str:
    text = text.replace("­", "")
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    text = re.sub(r"\.{4,}", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _windows(words: list[str], size: int, overlap: int):
    step = size - overlap
    for start in range(0, max(len(words) - overlap, 1), step):
        yield start, words[start:start + size]


def chunk_pages(source: str, pages: list[tuple[int, str]],
                size: int = CHUNK_WORDS, overlap: int = OVERLAP_WORDS) -> list[Chunk]:
    """Chunk page-by-page text (PDF or plain text)."""
    chunks = []
    for page, text in pages:
        words = text.split()
        if len(words) < MIN_WORDS:
            continue
        for n, (_, piece) in enumerate(_windows(words, size, overlap)):
            chunks.append(Chunk(f"{Path(source).stem}-p{page}-{n}", source, page, " ".join(piece)))
    return chunks


def _key(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()


def chunk_sections(source: str, md: str, toc_pages: dict[str, int] | None = None,
                   size: int = CHUNK_WORDS, overlap: int = OVERLAP_WORDS) -> list[Chunk]:
    """Chunk section-tagged text; each chunk carries its section title and an estimated page."""
    toc_pages = toc_pages or {}
    sections, title, buf = [], "", []
    for line in md.splitlines():
        if line.startswith("<!--"):
            continue
        if line.startswith("#"):
            if buf:
                sections.append((title, " ".join(buf)))
            title, buf = line.lstrip("#").strip(), []
        elif line.strip():
            text = line.strip()
            # end every line as a sentence, so a caption like "Figure 5: ..." does not merge into the next sentence
            buf.append(text if text[-1] in ".!?:;|" else text + ".")
    if buf:
        sections.append((title, " ".join(buf)))

    # start page of each section from the table of contents; sections not listed inherit the last one
    starts, page = [], 1
    for title, _ in sections:
        k = _key(title)
        page = toc_pages.get(k) or next((p for t, p in toc_pages.items() if k and (t.startswith(k) or k.startswith(t))), page)
        starts.append(page)

    chunks = []
    for i, (title, text) in enumerate(sections):
        words = _clean(text).split()
        if len(words) < MIN_WORDS:
            continue
        p0 = starts[i]
        p1 = next((p for p in starts[i + 1:] if p > p0), p0 + 1)
        for n, (start, piece) in enumerate(_windows(words, size, overlap)):
            est = p0 + int((p1 - p0) * start / max(len(words), 1))
            chunks.append(Chunk(f"{Path(source).stem}-s{i}-{n}", source, est, " ".join(piece), title))
    return chunks


def read_pages(path: Path) -> list[tuple[int, str]]:
    if path.suffix.lower() == ".pdf":
        from pypdf import PdfReader
        return [(i + 1, _clean(p.extract_text() or "")) for i, p in enumerate(PdfReader(str(path)).pages)]
    raw = path.read_text(encoding="utf-8", errors="ignore")
    return [(i + 1, _clean(part)) for i, part in enumerate(raw.split("\f"))]


def build_corpus(corpus_dir: Path | str, out_file: Path | str) -> list[Chunk]:
    corpus_dir, out_file = Path(corpus_dir), Path(out_file)
    files = sorted(p for p in corpus_dir.iterdir() if p.suffix.lower() in {".pdf", ".txt", ".md"})
    if not files:
        raise FileNotFoundError(f"No .md, .pdf or .txt files in {corpus_dir}")
    chunks = []
    for f in files:
        if f.suffix.lower() == ".md":
            toc = f.with_suffix(".pages.json")
            chunks += chunk_sections(f.name, f.read_text(), json.loads(toc.read_text()) if toc.exists() else None)
        else:
            chunks += chunk_pages(f.name, read_pages(f))
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with open(out_file, "w") as fh:
        for c in chunks:
            fh.write(json.dumps(asdict(c)) + "\n")
    return chunks


def load_chunks(path: Path | str) -> list[Chunk]:
    with open(path) as fh:
        return [Chunk(**json.loads(line)) for line in fh if line.strip()]
