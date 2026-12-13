"""Question difficulty: Beginner / Intermediate / Advanced (asked for by the physics instructor).

Older data and AI answers may still say kolay / orta / zor (or easy / medium / hard); norm() maps them.
"""
from __future__ import annotations

LEVELS = ("beginner", "intermediate", "advanced")
LABELS = {"beginner": "Beginner", "intermediate": "Intermediate", "advanced": "Advanced"}
_ALIASES = {
    "beginner": "beginner", "kolay": "beginner", "easy": "beginner", "basic": "beginner", "baslangic": "beginner",
    "intermediate": "intermediate", "orta": "intermediate", "medium": "intermediate",
    "advanced": "advanced", "zor": "advanced", "hard": "advanced", "ileri": "advanced",
}
OLD = {"kolay": "beginner", "orta": "intermediate", "zor": "advanced"}


def guess(steps) -> str:
    """Level of a question that has none (old imports, PDF samples), from its length:
    1 step = beginner, 2-3 steps = intermediate, 4+ steps = advanced."""
    n = len([s for s in steps or [] if not isinstance(s, dict) or s.get("text") or s.get("casio_expr") or s.get("latex")])
    return "beginner" if n <= 1 else ("intermediate" if n <= 3 else "advanced")


def norm(value, default: str | None = None) -> str | None:
    """'Orta' → 'intermediate'; unknown → default."""
    v = str(value or "").strip().lower().replace("ı", "i").replace("ç", "c").replace("ş", "s").replace("ğ", "g")
    return _ALIASES.get(v, default)
