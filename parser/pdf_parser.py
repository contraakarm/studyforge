"""Read lecture PDFs (and PPTX/DOCX/MD via MarkItDown) into structured pages, fully offline."""
from __future__ import annotations

import re
import statistics
from dataclasses import dataclass, field
from pathlib import Path

from .extractor import Page, extract_items, make_flashcards

try:
    import pymupdf  # PyMuPDF >= 1.24
except ImportError:  # pragma: no cover
    import fitz as pymupdf  # type: ignore

try:
    from markitdown import MarkItDown
except Exception:  # pragma: no cover - markitdown optional at runtime
    MarkItDown = None  # type: ignore

NOISE_RE = re.compile(r"^(\d{1,3}|page \d+( of \d+)?|©.*|copyright.*|slide \d+)$", re.I)


@dataclass
class ParsedDocument:
    title: str
    pages: list[Page]
    markdown: str = ""
    flashcards: list[dict] = field(default_factory=list)

    @property
    def counts(self) -> dict:
        c: dict[str, int] = {}
        for p in self.pages:
            for it in p.items:
                c[it.kind] = c.get(it.kind, 0) + 1
        c["pages"] = len(self.pages)
        c["flashcards"] = len(self.flashcards)
        return c


def _markitdown(path: Path) -> str:
    if MarkItDown is None:
        return ""
    try:
        return MarkItDown(enable_plugins=False).convert(str(path)).text_content or ""
    except Exception:
        return ""


def _pdf_pages(path: Path) -> list[Page]:
    doc = pymupdf.open(str(path))
    pages: list[Page] = []
    try:
        all_sizes = []
        raw = []
        for pno, page in enumerate(doc, start=1):
            d = page.get_text("dict", sort=True)
            blocks = []
            for b in d.get("blocks", []):
                if b.get("type") != 0:
                    continue
                lines = []
                bsize = 0.0
                bold = False
                for ln in b.get("lines", []):
                    txt = "".join(sp.get("text", "") for sp in ln.get("spans", []))
                    sizes = [sp.get("size", 0) for sp in ln.get("spans", []) if sp.get("text", "").strip()]
                    if not txt.strip():
                        continue
                    if sizes:
                        bsize = max(bsize, max(sizes))
                        all_sizes.extend(sizes)
                    bold = bold or any((sp.get("flags", 0) & 16) for sp in ln.get("spans", []))
                    lines.append(txt.strip())
                if lines:
                    blocks.append({"lines": lines, "size": bsize, "bold": bold, "y": b["bbox"][1]})
            raw.append((pno, blocks))
        body = statistics.median(all_sizes) if all_sizes else 11
        for pno, blocks in raw:
            title = ""
            if blocks:
                biggest = max(blocks, key=lambda b: (b["size"], -b["y"]))
                if biggest["size"] >= body * 1.25 and len(" ".join(biggest["lines"])) < 120:
                    title = " ".join(biggest["lines"]).strip()
            paras: list[str] = []
            for b in blocks:
                text_lines = [l for l in b["lines"] if not NOISE_RE.match(l.strip())]
                if not text_lines:
                    continue
                joined = " ".join(text_lines).strip()
                if joined == title:
                    continue
                # split block into bullet items / logical lines
                cur = ""
                for l in text_lines:
                    starts_new = bool(re.match(r"^\s*(?:[•●▪◦‣\-–*]|\d+[.)])\s+", l)) or \
                        bool(re.match(r"^(Example|Solution|Given|Find|Step|Definition|Law)\b", l, re.I)) or \
                        ("=" in l and len(l) < 90 and "=" not in cur)
                    if starts_new and cur:
                        paras.append(cur.strip())
                        cur = l
                    else:
                        cur = (cur + " " + l) if cur else l
                    if cur.rstrip().endswith((".", "?", ":")) and len(cur) > 60:
                        paras.append(cur.strip())
                        cur = ""
                if cur.strip():
                    paras.append(cur.strip())
            pages.append(Page(pno, title, paras))
    finally:
        doc.close()
    return pages


def _markdown_pages(md: str) -> list[Page]:
    """Split MarkItDown output (pptx/docx/md) into pages at slide markers or headings."""
    chunks = re.split(r"\n(?=<!-- Slide number: \d+ -->|#{1,3} )", "\n" + md)
    pages, n = [], 0
    for ch in chunks:
        lines = [l.strip() for l in ch.strip().splitlines() if l.strip() and not l.startswith("<!--")]
        if not lines:
            continue
        n += 1
        title = ""
        if lines[0].startswith("#"):
            title = lines.pop(0).lstrip("#").strip()
        paras = [re.sub(r"[*_`]{1,2}", "", l) for l in lines if not re.match(r"^[-|: ]+$", l)]
        pages.append(Page(n, title, paras))
    return pages


def parse_document(path: str | Path, title: str | None = None) -> ParsedDocument:
    path = Path(path)
    md = _markitdown(path)
    if path.suffix.lower() == ".pdf":
        pages = _pdf_pages(path)
    else:
        if not md:
            md = path.read_text(encoding="utf-8", errors="ignore")
        pages = _markdown_pages(md)
    pages = extract_items(pages)
    doc_title = title or next((p.title for p in pages if p.title), "") or path.stem.replace("_", " ")
    return ParsedDocument(doc_title, pages, md, make_flashcards(pages))
