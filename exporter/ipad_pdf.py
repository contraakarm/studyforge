"""iPad-friendly formula & summary sheet generator (ReportLab + matplotlib mathtext, 100% offline).

Layout: portrait 4:3 (iPad 11" in portrait, also prints fine) or A4.
A wide ruled note column on the right (~33 % of width) and a ruled strip at the bottom
are left empty for handwriting with Apple Pencil (GoodNotes / Notability / Freeform).
"""
from __future__ import annotations

import io
import re
from datetime import date
from pathlib import Path
from typing import Iterable

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether, PageBreak, PageTemplate, Paragraph,
                                Spacer, Table, TableStyle)

PAGE_SIZES = {
    "ipad": (600.0, 800.0),          # 3:4 portrait = iPad 11" portrait aspect (approx.)
    "a4": (595.27, 841.89),
}
ACCENT = colors.HexColor("#6366f1")
INK = colors.HexColor("#111827")
MUTED = colors.HexColor("#6b7280")
RULE = colors.HexColor("#d7dbe3")
KIND_LABEL = {"definition": "Definition", "law": "Law / Principle", "equation": "Formula", "note": "Note",
              "example": "Example"}
KIND_COLOR = {"definition": "#0ea5e9", "law": "#f59e0b", "equation": "#6366f1", "note": "#10b981",
              "example": "#ec4899"}

_FONTS_READY = False
BODY_FONT, BOLD_FONT, MONO_FONT = "Helvetica", "Helvetica-Bold", "Courier"


def _register_fonts() -> None:
    """Use DejaVu Sans (shipped inside matplotlib) so ₂ ² θ → etc. render correctly."""
    global _FONTS_READY, BODY_FONT, BOLD_FONT, MONO_FONT
    if _FONTS_READY:
        return
    _FONTS_READY = True
    try:
        import matplotlib
        base = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
        pdfmetrics.registerFont(TTFont("DejaVu", str(base / "DejaVuSans.ttf")))
        pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(base / "DejaVuSans-Bold.ttf")))
        from reportlab.pdfbase.pdfmetrics import registerFontFamily
        registerFontFamily("DejaVu", normal="DejaVu", bold="DejaVu-Bold", italic="DejaVu", boldItalic="DejaVu-Bold")
        BODY_FONT, BOLD_FONT = "DejaVu", "DejaVu-Bold"
        pdfmetrics.registerFont(TTFont("DejaVuMono", str(base / "DejaVuSansMono.ttf")))
        MONO_FONT = "DejaVuMono"
    except Exception:
        pass


# --------------------------------------------------------------------------- LaTeX -> PNG
def _ce_to_math(s: str) -> str:
    """Minimal mhchem (\\ce{}) -> mathtext conversion: 2H2 + O2 -> 2H2O."""
    def conv(m):
        body = m.group(1)
        body = body.replace("<=>", r" \rightleftharpoons ").replace("->", r" \rightarrow ")
        body = re.sub(r"([A-Za-z\)])(\d+)", r"\1_{\2}", body)
        body = re.sub(r"\^\{?([0-9]*[+-])\}?", r"^{\1}", body)
        parts = re.split(r"(\\[a-z]+|[+])", body)
        out = []
        for p in parts:
            if not p.strip():
                out.append(p)
            elif p.startswith("\\") or p == "+":
                out.append(p)
            else:
                out.append(r"\mathrm{" + p.strip() + "}")
        return " ".join(out)
    return re.sub(r"\\ce\{((?:[^{}]|\{[^{}]*\})*)\}", conv, s)


def to_mathtext(latex: str) -> str:
    s = _ce_to_math(latex)
    reps = {r"\dfrac": r"\frac", r"\tfrac": r"\frac", r"\text": r"\mathrm", r"\!": "", r"\left": "",
            r"\right": "", r"\qquad": r"\quad", r"\imath": "i", r"\jmath": "j", r"\le ": r"\leq ",
            r"\ge ": r"\geq ", r"\Rightarrow": r"\Rightarrow"}
    for k, v in reps.items():
        s = s.replace(k, v)
    s = re.sub(r"\\mathrm\{([^{}]*)\}", lambda m: r"\mathrm{" + m.group(1).replace(" ", r"\ ") + "}", s)
    return s


def latex_to_png(latex: str, fontsize: int = 15, dpi: int = 220) -> tuple[bytes, float, float] | None:
    """Render LaTeX with matplotlib mathtext. Returns (png, width_pt, height_pt) or None."""
    if not latex.strip():
        return None
    try:
        import matplotlib
        matplotlib.use("Agg")
        from matplotlib import mathtext
        from matplotlib.font_manager import FontProperties
    except Exception:
        return None
    for candidate in (to_mathtext(latex), re.sub(r"\\[a-zA-Z]+\{([^{}]*)\}", r"\1", to_mathtext(latex))):
        buf = io.BytesIO()
        try:
            mathtext.math_to_image(f"${candidate}$", buf, prop=FontProperties(size=fontsize), dpi=dpi, format="png",
                                   color="#111827")
        except Exception:
            continue
        data = buf.getvalue()
        w, h = ImageReader(io.BytesIO(data)).getSize()
        return data, w * 72.0 / dpi, h * 72.0 / dpi
    return None


# --------------------------------------------------------------------------- page decoration
class _Sheet(BaseDocTemplate):
    def __init__(self, path, page, title, notes_ratio=0.33, bottom_ratio=0.16, **kw):
        self.page_w, self.page_h = page
        self.sheet_title = title
        self.margin = 26.0
        self.notes_w = self.page_w * notes_ratio
        self.bottom_h = self.page_h * bottom_ratio
        super().__init__(str(path), pagesize=page, leftMargin=self.margin, rightMargin=self.notes_w,
                         topMargin=48, bottomMargin=self.bottom_h, title=title, author="StudyForge", **kw)
        frame = Frame(self.margin, self.bottom_h, self.page_w - self.margin - self.notes_w - 10,
                      self.page_h - self.bottom_h - 48, id="content", leftPadding=0, rightPadding=0,
                      topPadding=0, bottomPadding=6)
        self.addPageTemplates([PageTemplate(id="sheet", frames=[frame], onPage=self._decorate)])

    def _decorate(self, canv, doc):
        W, H = self.page_w, self.page_h
        canv.saveState()
        # header band
        canv.setFillColor(ACCENT)
        canv.rect(0, H - 6, W, 6, stroke=0, fill=1)
        canv.setFillColor(INK)
        canv.setFont(BOLD_FONT, 10)
        canv.drawString(self.margin, H - 28, self.sheet_title[:70])
        canv.setFillColor(MUTED)
        canv.setFont(BODY_FONT, 8)
        canv.drawRightString(W - self.margin, H - 28, f"StudyForge · {date.today():%d.%m.%Y} · p. {doc.page}")
        # notes column (right)
        x0 = W - self.notes_w + 6
        canv.setStrokeColor(RULE)
        canv.setLineWidth(0.8)
        canv.line(x0, self.bottom_h - 4, x0, H - 40)
        canv.setFillColor(MUTED)
        canv.setFont(BOLD_FONT, 7.5)
        canv.drawString(x0 + 8, H - 50, "NOTES")
        canv.setLineWidth(0.35)
        canv.setDash(1, 2)
        y = H - 62
        while y > self.bottom_h + 6:
            canv.line(x0 + 8, y, W - 14, y)
            y -= 22
        # bottom strip
        canv.setDash()
        canv.setLineWidth(0.8)
        canv.line(self.margin, self.bottom_h - 4, W - 14, self.bottom_h - 4)
        canv.setFont(BOLD_FONT, 7.5)
        canv.drawString(self.margin, self.bottom_h - 16, "SCRATCH / WORKED EXAMPLE")
        canv.setLineWidth(0.35)
        canv.setDash(1, 2)
        y = self.bottom_h - 30
        while y > 18:
            canv.line(self.margin, y, W - 14, y)
            y -= 22
        canv.restoreState()


def _styles():
    _register_fonts()
    return {
        "h1": ParagraphStyle("h1", fontName=BOLD_FONT, fontSize=17, leading=21, textColor=INK, spaceAfter=2),
        "course": ParagraphStyle("course", fontName=BOLD_FONT, fontSize=8, leading=10, textColor=ACCENT,
                                 spaceAfter=2),
        "summary": ParagraphStyle("summary", fontName=BODY_FONT, fontSize=8.6, leading=12, textColor=MUTED,
                                  spaceAfter=8),
        "h2": ParagraphStyle("h2", fontName=BOLD_FONT, fontSize=10.5, leading=14, textColor=INK, spaceBefore=8,
                             spaceAfter=4, keepWithNext=1),
        "label": ParagraphStyle("label", fontName=BOLD_FONT, fontSize=8.8, leading=11.5, textColor=INK),
        "body": ParagraphStyle("body", fontName=BODY_FONT, fontSize=8.4, leading=11.5, textColor=INK,
                               alignment=TA_LEFT),
        "small": ParagraphStyle("small", fontName=BODY_FONT, fontSize=7.4, leading=9.6, textColor=MUTED),
        "code": ParagraphStyle("code", fontName=MONO_FONT, fontSize=8, leading=10, textColor=INK),
    }


def _esc(s: str) -> str:
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _inline_math_to_text(s: str) -> str:
    """Questions contain $...$; strip common commands for the plain-text PDF line."""
    def repl(m):
        t = _ce_to_math(m.group(1))
        t = re.sub(r"\\(mathrm|text|vec|hat)\{([^{}]*)\}", r"\2", t)
        t = t.replace(r"\imath", "i").replace(r"\jmath", "j").replace("\\ ", " ").replace("_{", "").replace("}", "")
        t = re.sub(r"\\[a-zA-Z]+", "", t).replace("{", "")
        return t
    return re.sub(r"\$([^$]+)\$", repl, s)


def _formula_flow(latex: str, max_w: float, fallback: str, st, fontsize: int = 15) -> object:
    img = latex_to_png(latex, fontsize=fontsize)
    if img:
        data, w, h = img
        scale = min(1.0, max_w / w) if w else 1.0
        return Image(io.BytesIO(data), width=w * scale, height=h * scale, hAlign="LEFT")
    return Paragraph(_esc(fallback or latex), st["code"])


def build_story(topics: list[dict], content_w: float, include_problems: bool = True) -> list:
    st = _styles()
    story: list = []
    for ti, t in enumerate(topics):
        if ti:
            story.append(PageBreak())
        story.append(Paragraph(_esc(t.get("course", "")).upper(), st["course"]))
        story.append(Paragraph(_esc(t["title"]), st["h1"]))
        if t.get("summary"):
            story.append(Paragraph(_esc(t["summary"]), st["summary"]))
        items = [i for i in t.get("items", []) if i["kind"] in ("equation", "law", "definition", "note")]
        formulas = [i for i in items if i["kind"] == "equation" or (i["kind"] == "law" and i.get("latex"))]
        concepts = [i for i in items if i not in formulas]
        if formulas:
            story.append(Paragraph("Key formulas", st["h2"]))
            rows = []
            for f in formulas:
                left = [Paragraph(_esc(f["title"] or KIND_LABEL[f["kind"]]), st["label"])]
                if f.get("body") and f["kind"] == "equation":
                    left.append(Paragraph(_esc(f["body"]), st["small"]))
                elif f["kind"] == "law":
                    left.append(Paragraph(_esc(f["body"]), st["small"]))
                rows.append([left, _formula_flow(f.get("latex") or "", content_w * 0.60 - 12, f.get("body", ""), st)])
            tbl = Table(rows, colWidths=[content_w * 0.40, content_w * 0.60])
            tbl.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LINEBELOW", (0, 0), (-1, -1), 0.4, RULE),
                ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 2), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("LINEBEFORE", (0, 0), (0, -1), 2.2, ACCENT),
            ]))
            story.append(tbl)
        if concepts:
            story.append(Paragraph("Definitions, laws & notes", st["h2"]))
            for c in concepts:
                col = KIND_COLOR.get(c["kind"], "#6366f1")
                para = Paragraph(f'<font color="{col}"><b>{KIND_LABEL.get(c["kind"], "")}</b></font> · '
                                 f'<b>{_esc(c["title"])}</b> — {_esc(c.get("body", ""))}', st["body"])
                block = [para]
                if c.get("latex"):
                    block.append(_formula_flow(c["latex"], content_w - 10, "", st, fontsize=11))
                block.append(Spacer(1, 4))
                story.append(KeepTogether(block))
        if include_problems and t.get("problems"):
            story.append(Paragraph("Worked examples (fx-82MS keys)", st["h2"]))
            for p in t["problems"][:3]:
                block = [Paragraph(f"<b>{_esc(p.get('title', ''))}</b> — {_esc(_inline_math_to_text(p['question']))}",
                                   st["body"])]
                for s in p.get("steps", []):
                    keys = " ".join(_group_keys(s.get("casio_keys") or []))
                    line = f"• {_esc(s.get('text', ''))}"
                    if keys:
                        line += f'<br/><font face="{MONO_FONT}" size="7.4" color="#4338ca">{_esc(keys)}</font>'
                        if s.get("result"):
                            line += f' <font size="7.4" color="#6b7280">→ {_esc(s["result"])} {_esc(s.get("unit", ""))}</font>'
                    block.append(Paragraph(line, st["small"]))
                if p.get("answer"):
                    block.append(Paragraph(f"<b>Answer:</b> {_esc(p['answer'])}", st["small"]))
                block.append(Spacer(1, 6))
                story.append(KeepTogether(block))
    return story


def _group_keys(keys: Iterable[str]) -> list[str]:
    """Merge consecutive digit presses into one token: 2 5 . 0 -> 25.0 ; wrap keys in [ ]."""
    out, num = [], ""
    for k in keys:
        if re.fullmatch(r"[0-9.]", k):
            num += k
            continue
        if num:
            out.append(num)
            num = ""
        out.append(f"[{k}]")
    if num:
        out.append(num)
    return out


def export_topics_pdf(topics: list[dict], out_path: str | Path, page: str = "ipad", title: str | None = None,
                      include_problems: bool = True) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    size = PAGE_SIZES.get(page, PAGE_SIZES["ipad"])
    _register_fonts()
    title = title or ("Formula Sheet – " + ", ".join(t["title"] for t in topics))
    doc = _Sheet(out_path, size, title)
    content_w = doc.page_w - doc.margin - doc.notes_w - 10
    doc.build(build_story(topics, content_w, include_problems))
    return out_path
