"""Final exam prep: which built-in topics each course's final covers, and how ready a student is on each.

Readiness per topic = different questions of that topic the student has solved correctly (step-by-step
in a lesson or in an exam) out of the lesson's questions. Nothing is generated; it reads what is stored.
"""
from __future__ import annotations

import json

from .db import Database

# Final topics per course, from the instructor's syllabus. A course missing here shows every topic.
FINALS: dict[str, dict] = {
    "Physics 1": {
        "note": "PHYS119 finali: Sears & Zemansky 7-11. bölümler (ara sınavdan sonraki konular), notun %60'ı. "
                "Bütünleme 1-11. bölümlerin hepsini kapsar.",
        "topics": ["potential energy and conservation of energy", "linear momentum and collisions",
                   "rotation of a rigid object about a fixed axis", "rolling motion and angular momentum",
                   "static equilibrium and elasticity"],
    },
}
ORDER = ["Physics 1", "Calculus 1", "General Chemistry 1"]


def _solved(db: Database, user_id: int) -> tuple[dict[str, set], dict[str, list[int]]]:
    """Per pool_key: the question ids this user got right, and [tries, right] over all attempts."""
    right: dict[str, set] = {}
    tries: dict[str, list[int]] = {}

    def add(key, pid, ok):
        if not key:
            return
        t = tries.setdefault(key, [0, 0])
        t[0] += 1
        if ok:
            t[1] += 1
            right.setdefault(key, set()).add(pid)

    for r in db.q("""SELECT COALESCE(s.pool_key, t.pool_key) k, s.problem_id pid, s.correct ok
                     FROM study_sessions s LEFT JOIN topics t ON t.id=s.topic_id WHERE s.user_id=?""", (user_id,)):
        add(r["k"], r["pid"], r["ok"])
    pool_of = {}
    for ex in db.q("SELECT detail_json FROM exams WHERE user_id=? AND finished_at IS NOT NULL", (user_id,)):
        try:
            detail = json.loads(ex["detail_json"] or "[]")
        except ValueError:
            continue
        for d in detail:
            pid = d.get("id")
            if pid not in pool_of:
                row = db.one("SELECT t.pool_key k FROM problems p JOIN topics t ON t.id=p.topic_id WHERE p.id=?", (pid,))
                pool_of[pid] = row["k"] if row else None
            add(pool_of[pid], pid, d.get("ok"))
    return right, tries


def overview(db: Database, user_id: int) -> list[dict]:
    from .builtin_lessons import BUILTIN
    from .service import pool_key

    rows = {r["pool_key"]: r for r in db.q(
        """SELECT l.id lesson_id, l.pool_key, l.topic_id, l.title,
                  (SELECT COUNT(*) FROM problems p WHERE p.topic_id=l.topic_id) n
           FROM lessons l""")}
    right, tries = _solved(db, user_id)
    courses: dict[str, list[dict]] = {}
    for b in BUILTIN:
        key = pool_key(b["topic"])
        r = rows.get(key)
        if not r:
            continue
        cfg = FINALS.get(b["course"])
        n = int(r["n"] or 0)
        ok = len(right.get(key, ()))
        t = tries.get(key, [0, 0])
        courses.setdefault(b["course"], []).append({
            "key": key, "title": r["title"], "week": b.get("week"), "lesson_id": r["lesson_id"], "topic_id": r["topic_id"],
            "questions": n, "solved": min(ok, n), "tries": t[0], "right": t[1],
            "ready": round(100 * min(ok, n) / n) if n else 0,
            "in_final": key in cfg["topics"] if cfg else True,
        })
    out = []
    for name in sorted(courses, key=lambda c: (ORDER.index(c) if c in ORDER else 99, c)):
        topics = sorted(courses[name], key=lambda x: (x["week"] or 99, x["title"]))
        final = [x for x in topics if x["in_final"]]
        q = sum(x["questions"] for x in final)
        cfg = FINALS.get(name)
        out.append({"course": name, "known": bool(cfg), "note": cfg["note"] if cfg else "", "topics": topics,
                    "ready": round(100 * sum(x["solved"] for x in final) / q) if q else 0,
                    "weakest": min(final, key=lambda x: (x["ready"], x["week"] or 99))["key"] if final else None})
    return out
