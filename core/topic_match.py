"""Find which hand-written course lesson (Erciyes weekly order) a photo / note belongs to.

Free and local: no AI call. The AI reader also gets the same list and picks a key from it, but this
matcher is the fallback when there is no key, the AI picks nothing, or the simple reader (Tesseract) was used.
"""
from __future__ import annotations

import math
import re
from functools import lru_cache

from .service import pool_key

STOP = set("""
the and for with from that this are was were has have its into onto per over under when then than also which what
how why where use used using each both only more most less some such their there these those your you can will not
but all any one two three four five first second third value values equation equations formula formulas unit units
law laws rule rules example examples problem problems find given answer note notes object objects case cases point
ile icin olan veya gibi kadar daha cok her bir iki uc ise ama fakat sonra once soru cevap ornek formul formulu
konu ders hafta not notlar degeri deger birim
""".split())


SHORT = {"ph", "poh", "ka", "kb", "ksp", "emf", "shm", "mol", "gas", "lim", "sin", "cos", "tan", "log", "ln"}


def _stem(w: str) -> str:
    """acids → acid, forces → force, energies → energy (English plurals only; enough for matching)."""
    if len(w) > 5 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 4 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
        return w[:-1]
    return w


def _words(text: str) -> list[str]:
    words = pool_key(re.sub(r"\\(?!sin|cos|tan|log|ln|lim)[a-zA-Z]+", " ", text or "")).split()
    return [_stem(w) for w in words if (len(w) >= 4 or w in SHORT) and w not in STOP]


def _tex(s: str) -> str:
    """LaTeX → compact comparable form ('W = F d \\cos\\theta' → 'w=fdcostheta')."""
    s = re.sub(r"\\(left|right|,|;|!|quad|qquad|text|mathrm|displaystyle|tfrac|dfrac)", "", s or "")
    s = s.replace("\\frac", "/").replace("\\", "")
    return re.sub(r"[\s{}$]+", "", s).lower()


@lru_cache(maxsize=1)
def _index() -> tuple[list[dict], dict[str, float]]:
    from .builtin_lessons import BUILTIN
    lessons, df = [], {}
    for les in BUILTIN:
        w: dict[str, float] = {}

        def add(text: str, weight: float) -> None:
            for t in set(_words(text)):
                w[t] = max(w.get(t, 0), weight)
        add(les.get("title", "") + " " + les.get("topic", ""), 3)
        for s in les.get("sections") or []:
            add(s.get("title", ""), 2)
            add(s.get("text", ""), 1)
        for f in les.get("formulas") or []:
            add(f.get("name", ""), 2)
        add(les.get("intro", ""), 1)
        texs = {_tex(f.get("latex", "")) for f in les.get("formulas") or []}
        lessons.append({"key": pool_key(les["topic"]), "title": les.get("title", ""), "week": les.get("week"),
                        "course": les.get("course", ""), "terms": w, "tex": {t for t in texs if len(t) >= 4}})
        for t in w:
            df[t] = df.get(t, 0) + 1
    n = len(lessons)
    idf = {t: math.log(1 + n / c) for t, c in df.items()}
    return lessons, idf


def catalog(course: str = "") -> list[dict]:
    """Built-in lessons ({key, title, week, course}); only that course's when the name is one of ours."""
    lessons, _ = _index()
    mine = [x for x in lessons if course and x["course"].lower() == course.lower()]
    return [{k: x[k] for k in ("key", "title", "week", "course")} for x in (mine or lessons)]


def prompt_list(course: str = "") -> str:
    """Every lesson (the upload may sit under the wrong course), the chosen course's first."""
    rows = sorted(catalog(), key=lambda x: x["course"].lower() != (course or "").lower())
    return "\n".join(f'- "{x["key"]}" · {x["course"]} hafta {x["week"]} · {x["title"]}' for x in rows)


def keys() -> set[str]:
    return {x["key"] for x in _index()[0]}


def info(key: str) -> dict | None:
    for x in catalog():
        if x["key"] == key:
            return x
    return None


def match(text: str, course: str = "", latex: list[str] | None = None) -> dict | None:
    """Best lesson for this text (+ formulas), or None when nothing fits clearly enough."""
    lessons, idf = _index()
    words = set(_words(text))
    texs = {_tex(x) for x in latex or []}
    scored = []
    for x in lessons:   # all courses: a chemistry photo filed under Physics 1 still finds its week
        s = sum(x["terms"][t] * idf[t] for t in words if t in x["terms"])
        s += 6 * len(texs & x["tex"])
        if course and x["course"].lower() == course.lower():
            s *= 1.3    # the course the student picked wins a close call
        scored.append((s, x))
    scored.sort(key=lambda p: -p[0])
    if not scored:
        return None
    best, top = scored[0]
    second = scored[1][0] if len(scored) > 1 else 0
    if best < 12 or best < second * 1.25:   # too little evidence, or two lessons equally likely
        return None
    return {k: top[k] for k in ("key", "title", "week", "course")} | {"score": round(best, 1)}
