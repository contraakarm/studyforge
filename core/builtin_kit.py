"""Small helpers to write built-in lessons compactly (see builtin_physics / builtin_calculus / builtin_chemistry)."""
from __future__ import annotations


def S(title: str, text: str) -> dict:
    return {"title": title, "text": text}


def F(name: str, latex: str, meaning: str = "") -> dict:
    return {"name": name, "latex": latex, "meaning": meaning}


def EX(title: str, question: str, steps: list[tuple[str, str]], answer: str) -> dict:
    return {"title": title, "question": question, "steps": [{"text": t, "latex": l} for t, l in steps], "answer": answer}


def ST(text: str, latex: str = "", expr: str = "", unit: str = "", hint: str = "") -> dict:
    s = {"text": text, "latex": latex, "hint": hint}
    if expr:
        s["casio_expr"] = expr
        s["unit"] = unit
    return s


def P(level: str, title: str, question: str, given: list[str], answer: str, steps: list[dict], angle: str = "Deg") -> dict:
    return {"level": level, "title": title, "question": question, "given": given, "answer": answer,
            "steps": steps, "angle_mode": angle}


def LESSON(course: str, week: int, topic: str, title: str, intro: str, sections: list[dict], formulas: list[dict],
           examples: list[dict], mistakes: list[str], problems: list[dict]) -> dict:
    return {"course": course, "week": week, "topic": topic, "title": title, "intro": intro, "sections": sections,
            "formulas": formulas, "examples": examples, "mistakes": mistakes, "problems": problems}
