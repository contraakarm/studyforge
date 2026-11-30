"""Generate English lecture-slide PDFs from the embedded sample notes (used to test the parser)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from reportlab.lib.pagesizes import landscape, A4  # noqa: E402
from reportlab.pdfgen import canvas  # noqa: E402

from exporter.ipad_pdf import _register_fonts  # noqa: E402
import exporter.ipad_pdf as ip  # noqa: E402
from sample_data.content import SAMPLES  # noqa: E402


def wrap(text, font, size, width, c):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if c.stringWidth(t, font, size) > width:
            lines.append(cur)
            cur = w
        else:
            cur = t
    if cur:
        lines.append(cur)
    return lines


def make(sample: dict, out: Path) -> Path:
    _register_fonts()
    W, H = landscape(A4)
    c = canvas.Canvas(str(out), pagesize=(W, H))
    c.setTitle(f"{sample['course']} – {sample['title']}")
    # cover
    c.setFont(ip.BOLD_FONT, 34)
    c.drawString(60, H - 220, sample["title"])
    c.setFont(ip.BODY_FONT, 16)
    c.drawString(60, H - 255, f"{sample['course']} – Lecture Notes")
    c.setFont(ip.BODY_FONT, 9)
    c.drawString(60, 40, "1")
    c.showPage()
    for i, sl in enumerate(sample["slides"], start=2):
        c.setFont(ip.BOLD_FONT, 26)
        c.drawString(60, H - 80, sl["title"])
        y = H - 130
        for line in sl["lines"]:
            for j, part in enumerate(wrap(line, ip.BODY_FONT, 15, W - 160, c)):
                c.setFont(ip.BODY_FONT, 15)
                c.drawString(60, y, ("• " if j == 0 else "  ") + part)
                y -= 22
            y -= 12
        c.setFont(ip.BODY_FONT, 9)
        c.drawString(60, 40, str(i))
        c.showPage()
    c.save()
    return out


if __name__ == "__main__":
    dest = ROOT / "sample_data" / "pdfs"
    dest.mkdir(parents=True, exist_ok=True)
    names = ["Physics1_Vectors_and_Kinematics.pdf", "GenChem1_Stoichiometry.pdf"]
    for s, n in zip(SAMPLES, names):
        print("wrote", make(s, dest / n))
