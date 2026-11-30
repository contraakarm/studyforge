"""Local accounts for StudyForge: PBKDF2-hashed passwords, session tokens, admin/member roles.

All data lives in the same local SQLite file. This protects the app on this Mac; it is not a
central online account system.
"""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import time
from datetime import datetime, timedelta

from .db import Database

ITERATIONS = 240_000
SESSION_DAYS = 14
MAX_FAILS, LOCK_SECONDS = 5, 60          # 5 wrong tries → 1 min lock, then 2, 4, 8 … min
LOCK_MAX, FAIL_WINDOW = 3600, 24 * 3600  # longest lock 1 h; failures are forgotten after a day
MIN_PASSWORD = 8
USERNAME_RE = re.compile(r"^[A-Za-z0-9_.\-çğıöşüÇĞİÖŞÜ]{3,32}$")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    display_name TEXT DEFAULT '',
    pw_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'member' CHECK (role IN ('admin','member')),
    active INTEGER NOT NULL DEFAULT 1,
    note TEXT DEFAULT '',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    last_login TEXT
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    expires_at TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_users_lower ON users(LOWER(username));
"""


class AuthError(ValueError):
    pass


def init(db: Database) -> None:
    _fails.clear()
    db.script(SCHEMA)


def hash_password(pw: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt.encode(), ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${salt}${dk.hex()}"


def verify_password(pw: str, stored: str) -> bool:
    try:
        _, it, salt, hexd = stored.split("$")
        dk = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt.encode(), int(it))
        return hmac.compare_digest(dk.hex(), hexd)
    except (ValueError, TypeError):
        return False


def _check_password(pw: str) -> None:
    if len(pw or "") < MIN_PASSWORD:
        raise AuthError(f"Şifre en az {MIN_PASSWORD} karakter olmalı")


def _check_username(u: str) -> str:
    u = (u or "").strip()
    if not USERNAME_RE.match(u):
        raise AuthError("Kullanıcı adı 3-32 karakter olmalı; harf, rakam, nokta, tire ve alt çizgi kullanılabilir")
    return u


def public(u: dict | None) -> dict | None:
    if not u:
        return None
    return {k: u[k] for k in ("id", "username", "display_name", "role", "active", "note", "created_at", "last_login")}


def needs_setup(db: Database) -> bool:
    return not db.one("SELECT id FROM users WHERE role='admin' LIMIT 1")


def create_user(db: Database, username: str, password: str, role: str = "member", display_name: str = "",
                note: str = "") -> dict:
    username = _check_username(username)
    _check_password(password)
    if role not in ("admin", "member"):
        raise AuthError("Geçersiz rol")
    if db.one("SELECT id FROM users WHERE LOWER(username)=LOWER(?)", (username,)):
        raise AuthError("Bu kullanıcı adı zaten var")
    with db.tx() as c:
        uid = c.execute("INSERT INTO users(username, display_name, pw_hash, role, note) VALUES (?,?,?,?,?)",
                        (username, display_name.strip()[:60], hash_password(password), role, note.strip()[:200])).lastrowid
    return public(db.one("SELECT * FROM users WHERE id=?", (uid,)))


_fails: dict[str, list[float]] = {}
_DUMMY_HASH = hash_password(secrets.token_hex(8))  # same work for unknown usernames (no timing hint)


def _lock_left(key: str, now: float) -> int:
    """Seconds this username is still locked after repeated wrong passwords (0 = free)."""
    recent = [t for t in _fails.get(key, []) if now - t < FAIL_WINDOW]
    if recent:
        _fails[key] = recent
    else:
        _fails.pop(key, None)
    if len(recent) < MAX_FAILS:
        return 0
    lock = min(LOCK_MAX, LOCK_SECONDS * 2 ** (len(recent) - MAX_FAILS))
    return max(0, int(recent[-1] + lock - now))


def login(db: Database, username: str, password: str) -> tuple[str, dict]:
    key = (username or "").strip().lower()
    now = time.time()
    left = _lock_left(key, now)
    if left:
        wait = f"{left // 60 + 1} dakika" if left >= 60 else f"{left} saniye"
        raise AuthError(f"Çok fazla hatalı deneme. {wait} sonra tekrar dene.")
    u = db.one("SELECT * FROM users WHERE LOWER(username)=LOWER(?)", ((username or "").strip(),))
    ok = verify_password(password or "", u["pw_hash"] if u else _DUMMY_HASH)
    if not u or not ok:
        _fails.setdefault(key, []).append(now)
        raise AuthError("Kullanıcı adı veya şifre hatalı")
    if not u["active"]:
        raise AuthError("Bu hesap yönetici tarafından donduruldu")
    _fails.pop(key, None)
    token = secrets.token_urlsafe(32)
    exp = (datetime.utcnow() + timedelta(days=SESSION_DAYS)).isoformat(timespec="seconds")
    with db.tx() as c:
        c.execute("INSERT INTO sessions(token_hash, user_id, expires_at) VALUES (?,?,?)", (_th(token), u["id"], exp))
        c.execute("UPDATE users SET last_login=? WHERE id=?", (datetime.now().isoformat(timespec="seconds"), u["id"]))
        c.execute("DELETE FROM sessions WHERE expires_at < ?", (datetime.utcnow().isoformat(timespec="seconds"),))
    return token, public(u)


def _th(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def user_for_token(db: Database, token: str | None) -> dict | None:
    if not token:
        return None
    row = db.one("""SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id
                    WHERE s.token_hash=? AND s.expires_at > ? AND u.active=1""",
                 (_th(token), datetime.utcnow().isoformat(timespec="seconds")))
    return public(row)


def logout(db: Database, token: str | None) -> None:
    if token:
        with db.tx() as c:
            c.execute("DELETE FROM sessions WHERE token_hash=?", (_th(token),))


def _admin_count(db: Database, exclude: int | None = None) -> int:
    return db.one("SELECT COUNT(*) n FROM users WHERE role='admin' AND active=1 AND id != ?", (exclude or -1,))["n"]


def update_user(db: Database, uid: int, actor_id: int, *, active: bool | None = None, role: str | None = None,
                password: str | None = None, display_name: str | None = None, note: str | None = None) -> dict:
    u = db.one("SELECT * FROM users WHERE id=?", (uid,))
    if not u:
        raise AuthError("Kullanıcı bulunamadı")
    sets, args = [], []
    if active is not None:
        if not active and uid == actor_id:
            raise AuthError("Kendi hesabını donduramazsın")
        if not active and u["role"] == "admin" and _admin_count(db, uid) == 0:
            raise AuthError("Son yöneticiyi donduramazsın")
        sets.append("active=?"), args.append(1 if active else 0)
    if role is not None:
        if role not in ("admin", "member"):
            raise AuthError("Geçersiz rol")
        if role == "member" and u["role"] == "admin" and _admin_count(db, uid) == 0:
            raise AuthError("Son yöneticinin yetkisini alamazsın")
        sets.append("role=?"), args.append(role)
    if password is not None:
        _check_password(password)
        sets.append("pw_hash=?"), args.append(hash_password(password))
    if display_name is not None:
        sets.append("display_name=?"), args.append(display_name.strip()[:60])
    if note is not None:
        sets.append("note=?"), args.append(note.strip()[:200])
    if sets:
        with db.tx() as c:
            c.execute(f"UPDATE users SET {', '.join(sets)} WHERE id=?", (*args, uid))
            if (active is False) or (password is not None and uid != actor_id) or role == "member":
                c.execute("DELETE FROM sessions WHERE user_id=?", (uid,))  # force re-login
    return public(db.one("SELECT * FROM users WHERE id=?", (uid,)))


def delete_user(db: Database, uid: int, actor_id: int) -> None:
    u = db.one("SELECT * FROM users WHERE id=?", (uid,))
    if not u:
        raise AuthError("Kullanıcı bulunamadı")
    if uid == actor_id:
        raise AuthError("Kendi hesabını silemezsin")
    if u["role"] == "admin" and _admin_count(db, uid) == 0:
        raise AuthError("Son yöneticiyi silemezsin")
    with db.tx() as c:
        c.execute("DELETE FROM sessions WHERE user_id=?", (uid,))
        c.execute("DELETE FROM card_progress WHERE user_id=?", (uid,))
        c.execute("DELETE FROM exams WHERE user_id=?", (uid,))
        c.execute("DELETE FROM topics WHERE owner_id=?", (uid,))  # their private uploads (cascades)
        c.execute("DELETE FROM study_sessions WHERE user_id=?", (uid,))
        c.execute("DELETE FROM usage_counts WHERE user_id=?", (uid,))
        c.execute("DELETE FROM users WHERE id=?", (uid,))


def change_own_password(db: Database, uid: int, old: str, new: str, keep_token: str | None = None) -> None:
    """Change your own password and sign out every other device (keep_token = this browser's session)."""
    u = db.one("SELECT * FROM users WHERE id=?", (uid,))
    if not u or not verify_password(old or "", u["pw_hash"]):
        raise AuthError("Mevcut şifre hatalı")
    _check_password(new)
    with db.tx() as c:
        c.execute("UPDATE users SET pw_hash=? WHERE id=?", (hash_password(new), uid))
        c.execute("DELETE FROM sessions WHERE user_id=? AND token_hash != ?", (uid, _th(keep_token or "")))
