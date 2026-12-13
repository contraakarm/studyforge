"""Upload limits for members (admins are exempt) so a free database / small server can't be filled up."""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

from .db import Database

MB = 1024 * 1024


def _env(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


DOC_MB = _env("SF_MEMBER_DOC_MB", 20)          # one PDF / PPTX / DOCX
PHOTO_MB = _env("SF_MEMBER_PHOTO_MB", 10)      # one photo
PHOTOS_PER_UPLOAD = _env("SF_MEMBER_PHOTOS", 20)
UPLOADS_PER_DAY = _env("SF_MEMBER_UPLOADS_DAY", 15)
QUOTA_MB = _env("SF_MEMBER_QUOTA_MB", 100)     # everything a member keeps stored
# shared Gemini key (the admin's): defaults, changeable in the admin panel (site_settings table)
AI_PER_DAY = _env("SF_MEMBER_AI_DAY", 25)        # AI uses per member per 24 h with the shared key
SITE_AI_PER_DAY = _env("SF_SITE_AI_DAY", 500)    # all members together per 24 h; Google's free quota is the real ceiling (no billing → never charged)
SITE_MB = _env("SF_SITE_LIMIT_MB", 400)        # whole site (Neon free = 512 MB) → stop member uploads before it's full

SCHEMA = """
CREATE TABLE IF NOT EXISTS upload_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    at TEXT NOT NULL,
    bytes INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_upload_log_user ON upload_log(user_id, at);
CREATE TABLE IF NOT EXISTS site_settings (
    key TEXT PRIMARY KEY,
    value TEXT
);
"""


def setting(db: Database, key: str, default: int) -> int:
    r = db.one("SELECT value FROM site_settings WHERE key=?", (key,))
    try:
        return int(r["value"]) if r else default
    except (TypeError, ValueError):
        return default


def set_setting(db: Database, key: str, value: int) -> None:
    with db.tx() as c:
        c.execute("INSERT INTO site_settings(key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                  (key, str(int(value))))


def member_ai_per_day(db: Database) -> int:
    return setting(db, "member_ai_per_day", AI_PER_DAY)


def site_ai_per_day(db: Database) -> int:
    return setting(db, "site_ai_per_day", SITE_AI_PER_DAY)


def shared_ai_usage(db: Database) -> dict:
    """Shared-key readings in the last 24 h: members vs admins."""
    rows = db.q("SELECT u.role, COUNT(*) n FROM upload_log l JOIN users u ON u.id=l.user_id "
                "WHERE l.at>=? AND l.bytes=-1 GROUP BY u.role", (_day_start(),))
    got = {r["role"]: int(r["n"]) for r in rows}
    return {"members": got.get("member", 0), "admins": got.get("admin", 0),
            "member_per_day": member_ai_per_day(db), "site_per_day": site_ai_per_day(db)}


class LimitError(Exception):
    def __init__(self, msg: str, status: int = 429):
        super().__init__(msg)
        self.status = status


def init(db: Database) -> None:
    db.script(SCHEMA)
    with db.tx() as c:  # photo topics from before sizes were tracked
        c.execute("UPDATE topics SET size_bytes = (SELECT COALESCE(SUM(LENGTH(i.data)), 0) FROM images i "
                  "WHERE i.topic_id = topics.id) WHERE COALESCE(size_bytes, 0) = 0 "
                  "AND EXISTS (SELECT 1 FROM images i WHERE i.topic_id = topics.id)")


def is_limited(user: dict | None) -> bool:
    return bool(user) and user.get("role") != "admin"


def _day_start() -> str:
    return (datetime.now(timezone.utc) - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%S")


def used_bytes(db: Database, uid: int) -> int:
    return int(db.one("SELECT COALESCE(SUM(size_bytes), 0) n FROM topics WHERE owner_id=?", (uid,))["n"] or 0)


def uploads_today(db: Database, uid: int) -> int:
    return int(db.one("SELECT COUNT(*) n FROM upload_log WHERE user_id=? AND at>=? AND bytes>=0",
                      (uid, _day_start()))["n"])


def ai_today(db: Database, uid: int) -> int:
    return int(db.one("SELECT COUNT(*) n FROM upload_log WHERE user_id=? AND at>=? AND bytes=-1",
                      (uid, _day_start()))["n"])


def check_ai(db: Database, user: dict) -> None:
    """Shared key only (bytes=-1 rows). Admins are never blocked, so the site owner can always read."""
    if not is_limited(user):
        return
    per = member_ai_per_day(db)
    if ai_today(db, user["id"]) >= per:
        raise LimitError(f"⛔ Ortak anahtarla günlük {per} okuma hakkın doldu. Menüden “🤖 Gemini anahtarım” ile "
                         "kendi ücretsiz anahtarını ekle, hemen ve sınırsız devam et (2 dakikada alınıyor).")
    if shared_ai_usage(db)["members"] >= site_ai_per_day(db):
        raise LimitError("⛔ Ortak yapay zekâ anahtarının bugünkü üye payı doldu. Menüden “🤖 Gemini anahtarım” ile "
                         "kendi ücretsiz anahtarını ekle, hemen devam et. Ya da yarın tekrar dene.")


def own_ai_today(db: Database, uid: int) -> int:
    return int(db.one("SELECT COUNT(*) n FROM upload_log WHERE user_id=? AND at>=? AND bytes=-2",
                      (uid, _day_start()))["n"])


def record_own_ai(db: Database, user: dict) -> None:
    with db.tx() as c:
        c.execute("INSERT INTO upload_log(user_id, at, bytes) VALUES (?,?,-2)",
                  (user["id"], datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")))


def reset_hint() -> str:
    """When Google's free daily quota resets (midnight Pacific), in Turkish time."""
    try:
        from zoneinfo import ZoneInfo
        la = datetime.now(ZoneInfo("America/Los_Angeles"))
        nxt = (la + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        return nxt.astimezone(ZoneInfo("Europe/Istanbul")).strftime("%H:%M")
    except Exception:  # noqa: BLE001 - no tz database
        return "11:00"


def record_ai(db: Database, user: dict) -> None:
    if user:  # admins too, so the panel shows the whole shared-key usage
        with db.tx() as c:
            c.execute("INSERT INTO upload_log(user_id, at, bytes) VALUES (?,?,-1)",
                      (user["id"], datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")))


def site_bytes(db: Database) -> int:
    return int(db.one("SELECT COALESCE(SUM(size_bytes), 0) n FROM topics")["n"] or 0)


def usage(db: Database, uid: int) -> dict:
    return {"used_mb": round(used_bytes(db, uid) / MB, 1), "quota_mb": QUOTA_MB,
            "uploads_today": uploads_today(db, uid), "uploads_per_day": UPLOADS_PER_DAY,
            "topics": int(db.one("SELECT COUNT(*) n FROM topics WHERE owner_id=?", (uid,))["n"])}


def check_before(db: Database, user: dict) -> None:
    """Called before an upload is processed."""
    if not is_limited(user):
        return
    if uploads_today(db, user["id"]) >= UPLOADS_PER_DAY:
        raise LimitError(f"Günlük yükleme sınırına ulaştın ({UPLOADS_PER_DAY} yükleme / 24 saat). Yarın tekrar dene.")
    if used_bytes(db, user["id"]) >= QUOTA_MB * MB:
        raise LimitError(f"Depolama alanın doldu ({QUOTA_MB} MB). Eski konularından birini silip yer açabilirsin.")
    if site_bytes(db) >= SITE_MB * MB:
        raise LimitError("Sitenin depolama alanı dolmak üzere, yükleme şimdilik kapalı. Yöneticiye haber ver.", 507)


def check_size(db: Database, user: dict, new_bytes: int) -> None:
    """Called once the stored size of the upload is known."""
    if not is_limited(user):
        return
    left = QUOTA_MB * MB - used_bytes(db, user["id"])
    if new_bytes > left:
        raise LimitError(f"Bu yükleme depolama alanına sığmıyor: {new_bytes / MB:.1f} MB, kalan {max(0, left) / MB:.1f} MB "
                         f"(toplam {QUOTA_MB} MB). Eski konularından birini silip yer açabilirsin.", 413)


def record(db: Database, user: dict, topic_id: int, size: int) -> None:
    with db.tx() as c:
        c.execute("UPDATE topics SET size_bytes=? WHERE id=?", (size, topic_id))
        if is_limited(user):
            c.execute("INSERT INTO upload_log(user_id, at, bytes) VALUES (?,?,?)",
                      (user["id"], datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S"), size))
