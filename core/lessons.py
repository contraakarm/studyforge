"""Topic lessons (konu anlatımı): generated once per topic by the AI, then reused by everyone.
Plus study sessions: every guided solve is recorded so the lesson can show where people get stuck."""
from __future__ import annotations

import json
from datetime import datetime, timezone

from .casio import enrich_steps
from .db import Database
from .service import pool_key, problem_row

SCHEMA = """
CREATE TABLE IF NOT EXISTS lessons (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pool_key TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    topic_id INTEGER REFERENCES topics(id) ON DELETE SET NULL,
    content TEXT NOT NULL,
    created_by INTEGER,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    views INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS study_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    topic_id INTEGER,
    problem_id INTEGER,
    pool_key TEXT,
    correct INTEGER DEFAULT 0,
    steps_total INTEGER DEFAULT 0,
    steps_ok INTEGER DEFAULT 0,
    hints INTEGER DEFAULT 0,
    seconds INTEGER DEFAULT 0,
    detail TEXT,
    created_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_sessions_user ON study_sessions(user_id, created_at);
CREATE INDEX IF NOT EXISTS ix_sessions_pool ON study_sessions(pool_key);
"""
from .levels import norm as level_norm


def init(db: Database) -> None:
    db.script(SCHEMA)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")


# ---------------------------------------------------------------- lessons
def find(db: Database, q: str) -> dict:
    """Exact lesson for the topic name if it exists, plus close matches from lessons and the shared pool."""
    key = pool_key(q)
    if not key:
        return {"key": "", "lesson": None, "similar": []}
    hit = db.one("SELECT id, title, pool_key FROM lessons WHERE pool_key=?", (key,))
    words = [w for w in key.split() if len(w) >= 3]
    similar: list[dict] = []
    if words:
        cond = " OR ".join(["pool_key LIKE ?"] * len(words))
        args = [f"%{w}%" for w in words]
        for r in db.q(f"SELECT id, title, pool_key FROM lessons WHERE ({cond}) AND pool_key<>? LIMIT 8", (*args, key)):
            similar.append({"lesson_id": r["id"], "title": r["title"], "key": r["pool_key"]})
    return {"key": key, "lesson": hit, "similar": similar}


def listing(db: Database) -> list[dict]:
    rows = db.q("""SELECT l.id, l.title, l.pool_key, l.views, l.created_at, l.content, c.name AS course,
                   (SELECT COUNT(DISTINCT s.user_id) FROM study_sessions s WHERE s.pool_key=l.pool_key) AS learners
                   FROM lessons l LEFT JOIN topics t ON t.id=l.topic_id LEFT JOIN courses c ON c.id=t.course_id
                   ORDER BY l.views DESC, l.id DESC""")
    for r in rows:
        try:
            r["week"] = json.loads(r.pop("content") or "{}").get("week")
        except (ValueError, AttributeError):
            r["week"] = None
    if any(r["week"] is None for r in rows):  # lessons saved before weeks existed
        from .builtin_lessons import BUILTIN
        weeks = {pool_key(b["topic"]): b.get("week") for b in BUILTIN}
        for r in rows:
            if r["week"] is None:
                r["week"] = weeks.get(r["pool_key"])
    return rows


def context_for(db: Database, key: str) -> str:
    """What the shared pool already knows about the topic (formulas/definitions), to keep the lesson consistent."""
    rows = db.q("""SELECT i.kind, i.title, i.latex FROM items i JOIN topics t ON t.id=i.topic_id
                   WHERE t.pool_key=? AND COALESCE(t.share,1)=1 AND i.kind IN ('equation','definition','law')
                   ORDER BY i.id LIMIT 40""", (key,))
    return "\n".join(f"- {r['title']}: {r['latex']}" for r in rows)


def _add_problem(db: Database, tid: int, p, i: int) -> dict | None:
    if not isinstance(p, dict) or not p.get("question"):
        return None
    p = dict(p)
    p.setdefault("title", f"Soru {i}")
    given = p.get("given") or []
    p["given"] = [given] if isinstance(given, str) else [str(g) for g in given]
    steps = p.get("steps") if isinstance(p.get("steps"), list) else []
    p["steps"] = enrich_steps([s if isinstance(s, dict) else {"text": str(s)} for s in steps], p.get("angle_mode", "Deg"))
    p["level"] = level_norm(p.get("level"), "intermediate")
    from .service import answer_ok, final_value
    if not answer_ok(p.get("answer", ""), final_value(p["steps"], p.get("angle_mode") or "Deg")[0]):
        return None   # written answer disagrees with the steps (AI-written lessons): leave the question out
    return {"id": db.add_problem(tid, p, "lesson"), "level": p["level"]}


def sync(db: Database, lesson_id: int, data: dict) -> bool:
    """Bring a stored (built-in) lesson up to date with ``data`` without losing anyone's study history:
    the text is replaced, formulas and problems that are new (by name/title) are added, nothing is deleted."""
    r = db.one("SELECT * FROM lessons WHERE id=?", (lesson_id,))
    if not r:
        return False
    content = json.loads(r["content"] or "{}")
    changed = False
    for k in ("intro", "sections", "examples", "mistakes", "week"):
        if content.get(k) != data.get(k):
            content[k] = data.get(k)
            changed = True
    title = str(data.get("title") or r["title"]).strip()[:120]
    tid = r["topic_id"]
    if tid:
        have = {x["title"] for x in db.q("SELECT title FROM items WHERE topic_id=? AND kind='equation'", (tid,))}
        for f in data.get("formulas") or []:
            name = str(f.get("name") or "")[:200]
            if name and name not in have:
                db.add_item(tid, "equation", name, str(f.get("meaning") or ""), str(f.get("latex") or ""))
                db.add_flashcard(tid, name[:300], str(f.get("latex") or ""), str(f.get("meaning") or ""), "lesson")
                changed = True
        titles = {x["title"] for x in db.q("SELECT title FROM problems WHERE topic_id=?", (tid,))}
        refs = content.setdefault("problems", [])
        for i, p in enumerate(data.get("problems") or [], 1):
            if isinstance(p, dict) and p.get("title") and p["title"] not in titles:
                ref = _add_problem(db, tid, p, i)
                if ref:
                    refs.append(ref)
                    changed = True
        # the built-in source decides each question's level (also re-levels older ones)
        now = {x["title"]: x["level"] for x in db.q("SELECT title, level FROM problems WHERE topic_id=?", (tid,))}
        for p in data.get("problems") or []:
            lvl = level_norm(p.get("level") if isinstance(p, dict) else None)
            if lvl and p.get("title") in now and now[p["title"]] != lvl:
                with db.tx() as c:
                    c.execute("UPDATE problems SET level=? WHERE topic_id=? AND title=?", (lvl, tid, p["title"]))
    if not changed and title == r["title"]:
        return False
    with db.tx() as c:
        c.execute("UPDATE lessons SET title=?, content=? WHERE id=?", (title, json.dumps(content, ensure_ascii=False), lesson_id))
        if tid:
            c.execute("UPDATE topics SET title=?, summary=? WHERE id=?", ("📖 " + title, str(data.get("intro") or "")[:600], tid))
    return True


def backfill_levels(db: Database) -> None:
    """Questions stored before levels were a column: take the level from the lesson that owns them."""
    if not db.one("SELECT id FROM problems WHERE level IS NULL AND origin='lesson' LIMIT 1"):
        return  # nothing left to do (every start after the first)
    for r in db.q("SELECT content FROM lessons"):
        try:
            refs = json.loads(r["content"] or "{}").get("problems") or []
        except ValueError:
            continue
        for ref in refs:
            if isinstance(ref, dict) and ref.get("id"):
                with db.tx() as c:
                    c.execute("UPDATE problems SET level=? WHERE id=? AND level IS NULL",
                              (level_norm(ref.get("level"), "intermediate"), ref["id"]))


def save(db: Database, key: str, data: dict, user_id: int | None, course: str | None = None) -> int:
    """Store a generated lesson: a shared topic (formulas + questions, feeds the pool) and the lesson text."""
    title = str(data.get("title") or key).strip()[:120]
    cid = db.get_or_create_course((course or data.get("course") or "Konu Anlatımları").strip()[:60], "📖")
    tid = db.create_topic(cid, "📖 " + title, "Konu anlatımı", str(data.get("intro") or "")[:600],
                          "", origin="lesson", owner_id=None)
    with db.tx() as c:
        c.execute("UPDATE topics SET pool_key=? WHERE id=?", (key, tid))
    for f in data.get("formulas") or []:
        if isinstance(f, dict) and (f.get("latex") or f.get("name")):
            db.add_item(tid, "equation", str(f.get("name") or "")[:200], str(f.get("meaning") or ""), str(f.get("latex") or ""))
            db.add_flashcard(tid, str(f.get("name") or "Formül")[:300], str(f.get("latex") or ""),
                             str(f.get("meaning") or ""), "lesson")
    probs = []
    for i, p in enumerate(data.get("problems") or [], 1):
        ref = _add_problem(db, tid, p, i)
        if ref:
            probs.append(ref)
    content = {k: data.get(k) for k in ("intro", "sections", "examples", "mistakes", "week")}
    content["problems"] = probs
    with db.tx() as c:
        return c.execute("INSERT INTO lessons(pool_key, title, topic_id, content, created_by) VALUES (?,?,?,?,?)",
                         (key, title, tid, json.dumps(content, ensure_ascii=False), user_id)).lastrowid


def get(db: Database, lesson_id: int) -> dict | None:
    r = db.one("SELECT * FROM lessons WHERE id=?", (lesson_id,))
    if not r:
        return None
    with db.tx() as c:
        c.execute("UPDATE lessons SET views=COALESCE(views,0)+1 WHERE id=?", (lesson_id,))
    content = json.loads(r["content"] or "{}")
    items = db.q("SELECT title, latex, body FROM items WHERE topic_id=? AND kind='equation' ORDER BY id",
                 (r["topic_id"],)) if r["topic_id"] else []
    probs = []
    for ref in content.pop("problems", []) or []:
        row = db.one("SELECT p.*, t.title topic FROM problems p JOIN topics t ON t.id=p.topic_id WHERE p.id=?", (ref["id"],))
        if row:
            probs.append(dict(problem_row(row), level=row.get("level") or level_norm(ref.get("level"), "intermediate")))
    from .levels import LEVELS
    probs.sort(key=lambda p: LEVELS.index(p["level"]))  # Beginner → Intermediate → Advanced (stable)
    return {"id": r["id"], "title": r["title"], "pool_key": r["pool_key"], "topic_id": r["topic_id"],
            "views": (r["views"] or 0) + 1, "formulas": items, "problems": probs, **content,
            "stats": topic_stats(db, r["pool_key"])}


# ---------------------------------------------------------------- study sessions
def record(db: Database, user_id: int, payload: dict) -> int:
    steps = payload.get("steps") if isinstance(payload.get("steps"), list) else []
    steps = [{"ok": bool(s.get("ok")), "hint": bool(s.get("hint")), "tries": int(s.get("tries") or 0)}
             for s in steps[:30] if isinstance(s, dict)]
    pid = payload.get("problem_id")
    row = db.one("SELECT p.topic_id, t.pool_key FROM problems p JOIN topics t ON t.id=p.topic_id WHERE p.id=?",
                 (int(pid),)) if pid else None
    with db.tx() as c:
        return c.execute(
            "INSERT INTO study_sessions(user_id, topic_id, problem_id, pool_key, correct, steps_total, steps_ok, hints, "
            "seconds, detail, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (user_id, row["topic_id"] if row else None, int(pid) if pid else None, row["pool_key"] if row else None,
             1 if payload.get("correct") else 0, len(steps), sum(s["ok"] for s in steps), sum(s["hint"] for s in steps),
             max(0, min(int(payload.get("seconds") or 0), 4 * 3600)), json.dumps(steps), _now())).lastrowid


def topic_stats(db: Database, key: str) -> dict:
    """Anonymous: how many people studied the topic, success rate and the step where people get stuck most."""
    rows = db.q("SELECT user_id, problem_id, correct, detail FROM study_sessions WHERE pool_key=?", (key,))
    if not rows:
        return {"sessions": 0, "learners": 0, "success": 0, "hard": []}
    per: dict = {}
    for r in rows:
        for i, s in enumerate(json.loads(r["detail"] or "[]")):
            d = per.setdefault((r["problem_id"], i), [0, 0])
            d[0] += 1
            d[1] += 0 if s.get("ok") and not s.get("hint") else 1
    hard = sorted(((v[1] / v[0], k, v[0]) for k, v in per.items() if v[0] >= 2 and v[1]), reverse=True)[:3]
    return {"sessions": len(rows), "learners": len({r["user_id"] for r in rows}),
            "success": round(100 * sum(r["correct"] for r in rows) / len(rows)),
            "hard": [{"problem_id": k[0], "step": k[1] + 1, "stuck_pct": round(100 * rate), "tries": n}
                     for rate, k, n in hard]}


def mine(db: Database, user_id: int) -> dict:
    recent = db.q("""SELECT s.id, s.problem_id, s.correct, s.steps_total, s.steps_ok, s.hints, s.seconds, s.created_at,
                     p.title problem, COALESCE(l.title, t.title) topic, l.id lesson_id
                     FROM study_sessions s LEFT JOIN problems p ON p.id=s.problem_id
                     LEFT JOIN topics t ON t.id=s.topic_id LEFT JOIN lessons l ON l.pool_key=s.pool_key
                     WHERE s.user_id=? ORDER BY s.id DESC LIMIT 40""", (user_id,))
    return {"recent": recent, "summary": summary(db, user_id)}


def summary(db: Database, user_id: int) -> dict:
    r = db.one("""SELECT COUNT(*) n, COALESCE(SUM(correct),0) ok, COALESCE(SUM(seconds),0) secs,
                  COUNT(DISTINCT pool_key) topics, MAX(created_at) last FROM study_sessions WHERE user_id=?""", (user_id,))
    n = int(r["n"])
    return {"solved": n, "correct": int(r["ok"]), "success": round(100 * int(r["ok"]) / n) if n else 0,
            "minutes": round(int(r["secs"]) / 60), "topics": int(r["topics"]), "last": r["last"]}


def admin_overview(db: Database) -> list[dict]:
    """Per member (admin panel only): how much and how well each one studies, and on which topics."""
    out = []
    for u in db.q("SELECT id, username, display_name, role FROM users ORDER BY LOWER(username)"):
        s = summary(db, u["id"])
        topics = db.q("""SELECT COALESCE(l.title, s.pool_key) topic, COUNT(*) n, SUM(s.correct) ok
                         FROM study_sessions s LEFT JOIN lessons l ON l.pool_key=s.pool_key
                         WHERE s.user_id=? AND s.pool_key IS NOT NULL GROUP BY COALESCE(l.title, s.pool_key)
                         ORDER BY n DESC LIMIT 5""", (u["id"],))
        out.append({"id": u["id"], "username": u["username"], "display_name": u["display_name"], "role": u["role"],
                    **s, "top_topics": [{"topic": t["topic"], "solved": int(t["n"]), "correct": int(t["ok"] or 0)}
                                        for t in topics]})
    return out
