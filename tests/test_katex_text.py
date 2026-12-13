"""KaTeX turns "·" into \\cdotp, which only works in math mode; inside \\text{} it renders as red error text."""
import re
from pathlib import Path

CORE = Path(__file__).resolve().parents[1] / "core"


def test_no_middle_dot_inside_text_blocks():
    bad = [(f.name, m.group(0)) for f in CORE.glob("*.py")
           for m in re.finditer(r"\\(?:text|mathrm)\{[^}]*·[^}]*\}", f.read_text())]
    assert not bad, bad
