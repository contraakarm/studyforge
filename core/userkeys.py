"""Members' own Gemini API keys: stored encrypted (Fernet), never sent back to the browser."""
from __future__ import annotations

import base64
import hashlib
import json
import os

from .db import Database


def _f(seed: str):
    from cryptography.fernet import Fernet
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(seed.encode()).digest()))


def _fernet():
    """SF_SECRET (generated once by Render, see render.yaml) encrypts; older derivations still decrypt.
    Without SF_SECRET (local app) the secret comes from server settings that are NOT in the database,
    so a copy of the database alone can't reveal the keys. Changing GEMINI_API_KEY no longer matters."""
    from cryptography.fernet import MultiFernet
    db_url = os.environ.get("DATABASE_URL") or ""
    seeds = [os.environ.get("SF_SECRET") or "", "studyforge|" + db_url,
             "studyforge|" + db_url + "|" + (os.environ.get("GEMINI_API_KEY") or "local")]
    return MultiFernet([_f(x) for x in dict.fromkeys(x for x in seeds if x)])


def init(db: Database) -> None:
    if db.pg:
        db.script("ALTER TABLE users ADD COLUMN IF NOT EXISTS gemini_key TEXT;\n"
                  "ALTER TABLE users ADD COLUMN IF NOT EXISTS ai_settings TEXT;")
        return
    cols = {r["name"] for r in db.q("PRAGMA table_info(users)")}
    for col in ("gemini_key", "ai_settings"):
        if col not in cols:
            with db.tx() as c:
                c.execute(f"ALTER TABLE users ADD COLUMN {col} TEXT")


DEFAULTS = {"mode": "neon", "questions": 4, "daily_cap": 0}   # daily_cap 0 = no own limit


def settings(db: Database, uid: int) -> dict:
    r = db.one("SELECT ai_settings FROM users WHERE id=?", (uid,))
    try:
        got = json.loads(r["ai_settings"]) if r and r["ai_settings"] else {}
    except ValueError:
        got = {}
    return clean({**DEFAULTS, **got})


def clean(d: dict) -> dict:
    from .vision import MODES
    mode = d.get("mode") if d.get("mode") in MODES else "neon"

    def num(v, lo, hi, default):
        try:
            return max(lo, min(hi, int(v)))
        except (TypeError, ValueError):
            return default
    return {"mode": mode, "questions": num(d.get("questions"), 1, 8, 4), "daily_cap": num(d.get("daily_cap"), 0, 500, 0)}


def save_settings(db: Database, uid: int, d: dict) -> dict:
    s = clean({**settings(db, uid), **d})
    with db.tx() as c:
        c.execute("UPDATE users SET ai_settings=? WHERE id=?", (json.dumps(s), uid))
    return s


def save(db: Database, uid: int, key: str) -> None:
    token = _fernet().encrypt(key.encode()).decode()
    with db.tx() as c:
        c.execute("UPDATE users SET gemini_key=? WHERE id=?", (token, uid))


def remove(db: Database, uid: int) -> None:
    with db.tx() as c:
        c.execute("UPDATE users SET gemini_key=NULL WHERE id=?", (uid,))


def get(db: Database, uid: int) -> str | None:
    r = db.one("SELECT gemini_key FROM users WHERE id=?", (uid,))
    if not r or not r["gemini_key"]:
        return None
    try:
        return _fernet().decrypt(r["gemini_key"].encode()).decode()
    except Exception:  # noqa: BLE001 - secret changed → treat as no key
        return None


def status(db: Database, uid: int) -> dict:
    k = get(db, uid)
    return {"has_key": bool(k), "hint": ("••••" + k[-4:]) if k and len(k) > 8 else ""}
