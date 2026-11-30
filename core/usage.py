"""Usage statistics (admin panel only): which features, courses and topics get used, and when.

Lightweight on purpose (free-tier Postgres): no raw event log, just hourly counters per member,
feature and item, bumped in the background so a page never waits on it. No third-party trackers.
"""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from .db import Database

SCHEMA = """
CREATE TABLE IF NOT EXISTS usage_counts (
    day TEXT NOT NULL,
    hour INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    feature TEXT NOT NULL,
    ref INTEGER NOT NULL DEFAULT 0,
    n INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (day, hour, user_id, feature, ref)
);
CREATE INDEX IF NOT EXISTS ix_usage_feature ON usage_counts(feature, day);
"""

TZ = timezone(timedelta(hours=3))  # Türkiye (no DST)
KEEP_DAYS = 400

# (method, path regex, feature, which number in the path is the ref) – first match wins
_ROUTES = [
    ("GET", r"/api/library", "acilis", None),
    ("GET", r"/api/topics/(\d+)", "konu", 1),
    ("GET", r"/api/lessons/(\d+)", "anlatim", 1),
    ("POST", r"/api/study-sessions", "adim_cozum", None),
    ("GET", r"/api/flashcards", "kartlar", None),
    ("POST", r"/api/flashcards/\d+/review", "kart_tekrar", None),
    ("GET", r"/api/problems", "sorular", None),
    ("POST", r"/api/generate", "soru_uret", None),
    ("POST", r"/api/exams", "sinav", None),
    ("POST", r"/api/exams/\d+/submit", "sinav_bitir", None),
    ("POST", r"/api/upload(-images)?", "yukleme", None),
    ("POST", r"/api/topics/\d+/(analyze|ocr)", "ai_okuma", None),
    ("GET", r"/api/search", "arama", None),
    ("POST", r"/api/export", "pdf", None),
    ("GET", r"/api/topics/\d+/markdown", "pdf", None),
    ("GET", r"/api/casio", "casio", None),
]
_COMPILED = [(m, re.compile(p + r"$"), f, g) for m, p, f, g in _ROUTES]

LABELS = {
    "acilis": "🏠 Uygulamayı açma", "konu": "📖 Konu açma", "anlatim": "🎓 Konu anlatımı",
    "adim_cozum": "🧩 Adım adım çözüm", "kartlar": "🃏 Kartlar", "kart_tekrar": "🔁 Kart tekrarı",
    "sorular": "❓ Sorular", "soru_uret": "🎲 Yeni soru üretme", "sinav": "📝 Sınav başlatma",
    "sinav_bitir": "✅ Sınav bitirme", "yukleme": "📤 Yükleme (PDF/foto)", "ai_okuma": "🤖 Yapay zekâ okuma",
    "arama": "🔎 Arama", "pdf": "📄 PDF/indirme", "casio": "🧮 Casio hesap",
}

_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="usage")


def init(db: Database) -> None:
    db.script(SCHEMA)


def classify(method: str, path: str) -> tuple[str, int] | None:
    for m, rx, feature, grp in _COMPILED:
        if m == method:
            hit = rx.match(path)
            if hit:
                return feature, int(hit.group(grp)) if grp else 0
    return None


def _bump(db: Database, user_id: int, feature: str, ref: int, now: datetime | None = None) -> None:
    t = (now or datetime.now(TZ)).astimezone(TZ)
    try:
        with db.tx() as c:
            c.execute("INSERT INTO usage_counts(day, hour, user_id, feature, ref, n) VALUES (?,?,?,?,?,1) "
                      "ON CONFLICT(day, hour, user_id, feature, ref) DO UPDATE SET n = usage_counts.n + 1",
                      (t.strftime("%Y-%m-%d"), t.hour, user_id, feature, ref))
    except Exception as e:  # noqa: BLE001 - statistics must never break the site
        print("usage:", e)


def track(db: Database, user_id: int, method: str, path: str) -> None:
    """Count one request in the background (never slows down or breaks the request)."""
    hit = classify(method, path)
    if hit:
        _pool.submit(_bump, db, user_id, hit[0], hit[1])


def flush() -> None:
    """Wait for queued counts (tests)."""
    _pool.submit(lambda: None).result()


def overview(db: Database, days: int = 30, include_admins: bool = False) -> dict:
    days = max(1, min(int(days), 365))
    today = datetime.now(TZ).date()
    start = (today - timedelta(days=days - 1)).isoformat()
    with db.tx() as c:  # keep the table small
        c.execute("DELETE FROM usage_counts WHERE day < ?", ((today - timedelta(days=KEEP_DAYS)).isoformat(),))

    who = "" if include_admins else " AND u.user_id NOT IN (SELECT id FROM users WHERE role='admin')"
    base = f"FROM usage_counts u WHERE u.day >= ?{who}"
    rows = db.q(f"SELECT u.day, u.hour, u.user_id, u.feature, u.ref, u.n {base}", (start,))

    def active_since(d: int) -> int:
        cut = (today - timedelta(days=d - 1)).isoformat()
        r = db.one(f"SELECT COUNT(DISTINCT u.user_id) k FROM usage_counts u WHERE u.day >= ?{who}", (cut,))
        return int(r["k"] or 0)

    members = db.one("SELECT COUNT(*) k FROM users WHERE role<>'admin' AND COALESCE(active,1)=1")
    daily = {(today - timedelta(days=i)).isoformat(): [set(), 0] for i in range(days - 1, -1, -1)}
    hours, weekdays = [0] * 24, [0] * 7
    feats: dict[str, list] = {}
    per_user: dict[int, list] = {}
    for r in rows:
        n = int(r["n"])
        if r["day"] in daily:
            daily[r["day"]][0].add(r["user_id"])
            daily[r["day"]][1] += n
        hours[int(r["hour"])] += n
        weekdays[datetime.fromisoformat(r["day"]).weekday()] += n
        f = feats.setdefault(r["feature"], [0, set()])
        f[0] += n
        f[1].add(r["user_id"])
        pu = per_user.setdefault(r["user_id"], [0, set(), ""])
        pu[0] += n
        pu[1].add(r["day"])
        pu[2] = max(pu[2], r["day"])

    # topics: only shared ones by name; members' private uploads stay private, counted as one line
    topics = db.q(f"""SELECT t.id, t.title, t.owner_id, c.name course, SUM(u.n) n, COUNT(DISTINCT u.user_id) users
                      FROM usage_counts u JOIN topics t ON t.id=u.ref LEFT JOIN courses c ON c.id=t.course_id
                      WHERE u.feature='konu' AND u.day >= ?{who} GROUP BY t.id, t.title, t.owner_id, c.name""", (start,))
    lessons = db.q(f"""SELECT l.id, l.title, c.name course, SUM(u.n) n, COUNT(DISTINCT u.user_id) users
                       FROM usage_counts u JOIN lessons l ON l.id=u.ref LEFT JOIN topics t ON t.id=l.topic_id
                       LEFT JOIN courses c ON c.id=t.course_id
                       WHERE u.feature='anlatim' AND u.day >= ?{who} GROUP BY l.id, l.title, c.name""", (start,))
    courses: dict[str, int] = {}
    private = [0, 0]
    shared = []
    for t in topics:
        if t["owner_id"]:
            private[0] += int(t["n"])
            private[1] += 1
            courses["Üyelerin kendi yüklemeleri"] = courses.get("Üyelerin kendi yüklemeleri", 0) + int(t["n"])
            continue
        shared.append({"title": t["title"], "course": t["course"] or "—", "views": int(t["n"]), "users": int(t["users"])})
        courses[t["course"] or "—"] = courses.get(t["course"] or "—", 0) + int(t["n"])
    for l_ in lessons:
        courses[l_["course"] or "Konu anlatımı"] = courses.get(l_["course"] or "Konu anlatımı", 0) + int(l_["n"])

    names = {u["id"]: u for u in db.q("SELECT id, username, display_name FROM users")}
    top_members = sorted(per_user.items(), key=lambda kv: -kv[1][0])[:10]
    return {
        "days": days,
        "kpi": {"today": active_since(1), "week": active_since(7), "month": active_since(30),
                "members": int(members["k"] or 0), "actions": sum(v[1] for v in daily.values())},
        "daily": [{"day": d, "users": len(v[0]), "actions": v[1]} for d, v in daily.items()],
        "features": sorted(({"key": k, "label": LABELS.get(k, k), "actions": v[0], "users": len(v[1])}
                            for k, v in feats.items()), key=lambda x: -x["actions"]),
        "courses": sorted(({"course": k, "views": v} for k, v in courses.items()), key=lambda x: -x["views"]),
        "topics": sorted(shared, key=lambda x: -x["views"])[:15],
        "private_topics": {"views": private[0], "topics": private[1]},
        "lessons": sorted(({"title": l_["title"], "course": l_["course"] or "—", "views": int(l_["n"]),
                            "users": int(l_["users"])} for l_ in lessons), key=lambda x: -x["views"])[:15],
        "hours": hours,
        "weekdays": weekdays,
        "members_top": [{"name": (names.get(uid) or {}).get("display_name") or (names.get(uid) or {}).get("username", "?"),
                         "username": (names.get(uid) or {}).get("username", "?"), "actions": v[0],
                         "active_days": len(v[1]), "last": v[2]} for uid, v in top_members],
    }
