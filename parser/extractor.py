"""Heuristic classifier: headings, definitions, laws, equations and worked examples."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .latexify import looks_like_equation, to_latex

EXAMPLE_RE = re.compile(r"^\s*(example|sample problem|worked example|problem|exercise|practice problem|question)\b[\s\d.:#)-]*", re.I)
LAW_RE = re.compile(r"\b(law|principle|theorem|postulate|hypothesis)\b|\b\w+ rule\s*[:—–]", re.I)
LAW_STATE_RE = re.compile(r"\b(states? that|says that|:|—|–)", re.I)
DEF_COLON_RE = re.compile(r"^\s*([A-Z][A-Za-z0-9'’()\-/ ]{1,48}?)\s*[:—–]\s+(.{8,})$")
DEF_PHRASE_RE = re.compile(
    r"^\s*(?:an?\s+|the\s+)?([A-Za-z][A-Za-z0-9'’\- ]{1,48}?)\s+(?:is|are)\s+(?:defined as|called|known as|the|an?)\s+(.{8,})$",
    re.I)
DEF_WORD_RE = re.compile(r"^\s*definitions?\s*[:\-–]?\s*", re.I)
EQ_LABEL_RE = re.compile(r"^\s*([A-Za-z][A-Za-z0-9 '’()\-/]{2,48}?)\s*[:—–]\s*(.+)$")
BULLET_RE = re.compile(r"^\s*(?:[•●▪◦‣\-–*]|\d+[.)])\s+")
SOLUTION_RE = re.compile(r"^\s*(solution|answer|given|find|step\s*\d+)\b", re.I)


@dataclass
class Item:
    kind: str
    title: str
    body: str = ""
    latex: str = ""


@dataclass
class Page:
    page_no: int
    title: str
    paragraphs: list[str]
    items: list[Item] = field(default_factory=list)

    @property
    def clean_text(self) -> str:
        return (self.title + "\n" if self.title else "") + "\n".join(self.paragraphs)


def _clean(p: str) -> str:
    p = BULLET_RE.sub("", p)
    return re.sub(r"\s+", " ", p).strip()


def classify(paragraph: str, page_title: str = "") -> Item | None:
    p = _clean(paragraph)
    if len(p) < 3:
        return None
    if EXAMPLE_RE.match(p):
        return Item("example", page_title or "Example", p)
    if LAW_RE.search(p[:80]) and (LAW_STATE_RE.search(p) or len(p) > 40):
        m = re.match(r"^(.{3,70}?)(?:\s*[:—–]\s*|\s+states? that\s+)(.+)$", p, re.I)
        name, body = (m.group(1).strip(), m.group(2).strip()) if m else (page_title or "Law", p)
        eq = _embedded_equation(body)
        return Item("law", name, body, to_latex(eq) if eq else "")
    if looks_like_equation(p):
        m = EQ_LABEL_RE.match(p)
        if m and not looks_like_equation(m.group(1)) and looks_like_equation(m.group(2)):
            label, rest = m.group(1).strip(), m.group(2).strip()
            eq, note = _split_note(rest)
            if _wordy(eq):  # "Displacement: the change in position, Δx = x − x₀"
                emb = _embedded_equation(rest)
                return Item("definition", label, rest, to_latex(emb) if emb else "")
            return Item("equation", label, note, to_latex(eq))
        m = re.match(r"^([A-Z%][A-Za-z% ]{2,40}?)\s*=\s*(.+)$", p)
        if m and len(p) < 130 and not re.search(r"\b(is|are|was|the|of|to)\b", m.group(1)):
            return Item("equation", m.group(1).strip(), "", to_latex(p))
        if _wordy(p):
            emb = _embedded_equation(p)
            return Item("note", page_title or "Note", p, to_latex(emb) if emb else "") if emb else None
        eq, note = _split_note(p)
        return Item("equation", page_title or "Formula", note, to_latex(eq))
    p2 = DEF_WORD_RE.sub("", p)
    m = DEF_COLON_RE.match(p2)
    if m and len(m.group(1).split()) <= 6 and len(m.group(2).split()) >= 3:
        term, body = m.group(1).strip(), m.group(2).strip()
        eq = _embedded_equation(body)
        if looks_like_equation(body) and not re.search(r"[a-z]{4,}\s+[a-z]{4,}", body):
            return Item("equation", term, body, to_latex(body))
        return Item("definition", term, body, to_latex(eq) if eq else "")
    m = DEF_PHRASE_RE.match(p2)
    if m and len(m.group(1).split()) <= 5:
        return Item("definition", m.group(1).strip().capitalize(), p)
    return None


def _wordy(s: str) -> bool:
    return len(re.findall(r"\b[a-z]{4,}\b", s)) >= 3


def _split_note(s: str) -> tuple[str, str]:
    """'Ax = A cos θ (θ measured from +x)' -> ('Ax = A cos θ', 'θ measured from +x')"""
    m = re.search(r"\s*\(([^()]*)\)\s*\.?$", s)
    if m and len(re.findall(r"[A-Za-z]{4,}", m.group(1))) >= 2:
        return s[:m.start()].strip(), m.group(1).strip()
    return s, ""


def _embedded_equation(text: str) -> str:
    # "...: v = v0 + at" or "(F = ma)"
    m = re.search(r"\(([^()]*=[^()]*)\)", text)
    if m and looks_like_equation(m.group(1)):
        return m.group(1)
    for part in re.split(r"[;]\s+|,\s+(?=[^,]*=)|:\s+|\.\s+", text):
        part = re.sub(r"^.*?\b(with|is|where|then)\s+(?=\S+\s*=)", "", part)
        if looks_like_equation(part) and len(re.findall(r"[A-Za-z]{4,}", part)) <= 2:
            return part
    return ""


def extract_items(pages: list[Page]) -> list[Page]:
    for pg in pages:
        items: list[Item] = []
        if pg.title:
            items.append(Item("heading", pg.title))
        paras = pg.paragraphs
        i = 0
        while i < len(paras):
            it = classify(paras[i], pg.title)
            if it and it.kind == "example":
                # attach following solution / given lines to the example
                j = i + 1
                extra = []
                while j < len(paras) and (SOLUTION_RE.match(_clean(paras[j])) or looks_like_equation(_clean(paras[j]))):
                    extra.append(_clean(paras[j]))
                    j += 1
                if extra:
                    it.body = it.body + "\n" + "\n".join(extra)
                items.append(it)
                i = j
                continue
            if it:
                items.append(it)
            i += 1
        # dedupe
        seen, uniq = set(), []
        for it in items:
            key = (it.kind, it.title.lower(), it.body.lower()[:60], it.latex)
            if key not in seen:
                seen.add(key)
                uniq.append(it)
        pg.items = uniq
    return pages


def make_flashcards(pages: list[Page]) -> list[dict]:
    cards = []
    for pg in pages:
        for it in pg.items:
            if it.kind == "definition":
                cards.append({"front": f"Define: {it.title}", "back_latex": it.latex, "back_text": it.body})
            elif it.kind == "law":
                cards.append({"front": f"State: {it.title}", "back_latex": it.latex, "back_text": it.body})
            elif it.kind == "equation" and it.latex:
                label = it.title if it.title and it.title != pg.title else f"Key formula ({pg.title or 'slide ' + str(pg.page_no)})"
                cards.append({"front": f"Formula: {label}", "back_latex": it.latex,
                              "back_text": f"From slide {pg.page_no}: {pg.title}".strip()})
    return cards
