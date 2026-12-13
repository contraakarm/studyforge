"""Login log (admin panel only): who signed in, from which IP and which device.

Purpose: spot shared accounts. One student normally signs in from 1-2 devices (phone + laptop);
an account used on many different devices, or open on many at once, is probably being shared.
Rows older than KEEP_DAYS are deleted. Nothing is sent anywhere; it stays in our own database.
"""
from __future__ import annotations

import hashlib
import ipaddress
import re
from datetime import datetime, timedelta

from .db import Database

SCHEMA = """
CREATE TABLE IF NOT EXISTS logins (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    at TEXT NOT NULL,
    ip TEXT DEFAULT '',
    device TEXT DEFAULT '',
    ua TEXT DEFAULT '',
    token_hash TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS ix_logins_user ON logins(user_id, at);
"""

KEEP_DAYS = 90
WINDOW_DAYS = 30
SHARE_DEVICES = 3   # this many different devices in WINDOW_DAYS → warning
SHARE_OPEN = 3      # this many devices signed in at the same time → warning


def init(db: Database) -> None:
    db.script(SCHEMA)


def client_ip(headers, peer: str | None, behind_proxy: bool) -> str:
    """The visitor's IP. Online (Render, behind Cloudflare) the proxy names it in a header; locally it is the peer."""
    ip = ""
    if behind_proxy:
        ip = (headers.get("cf-connecting-ip") or headers.get("true-client-ip")
              or (headers.get("x-forwarded-for") or "").split(",")[0]).strip()
    ip = ip or (peer or "")
    try:
        return str(ipaddress.ip_address(ip))
    except ValueError:
        return ""


_OS = [  # first match wins
    (r"iPhone", "iPhone"), (r"iPad", "iPad"), (r"Android.*Mobile", "Android telefon"), (r"Android", "Android tablet"),
    (r"Windows", "Windows"), (r"Mac OS X|Macintosh", "Mac"), (r"CrOS", "Chromebook"), (r"Linux", "Linux"),
]
_BROWSER = [
    (r"Edg/", "Edge"), (r"OPR/|Opera", "Opera"), (r"SamsungBrowser", "Samsung Internet"), (r"YaBrowser", "Yandex"),
    (r"Firefox/|FxiOS", "Firefox"), (r"Chrome/|CriOS", "Chrome"), (r"Safari/", "Safari"),
]


def device_name(ua: str) -> str:
    """'iPhone · Safari', 'Windows · Chrome' … from the browser's User-Agent text."""
    ua = ua or ""
    os_ = next((n for p, n in _OS if re.search(p, ua)), "")
    br = next((n for p, n in _BROWSER if re.search(p, ua)), "")
    return " · ".join(x for x in (os_, br) if x) or "Bilinmeyen cihaz"


def record(db: Database, user_id: int, token: str, ip: str, ua: str) -> None:
    now = datetime.utcnow()
    th = hashlib.sha256(token.encode()).hexdigest()
    with db.tx() as c:
        c.execute("INSERT INTO logins(user_id, at, ip, device, ua, token_hash) VALUES (?,?,?,?,?,?)",
                  (user_id, now.isoformat(timespec="seconds"), ip[:45], device_name(ua), (ua or "")[:300], th))
        c.execute("DELETE FROM logins WHERE at < ?", ((now - timedelta(days=KEEP_DAYS)).isoformat(timespec="seconds"),))


def forget_user(db: Database, user_id: int) -> None:
    with db.tx() as c:
        c.execute("DELETE FROM logins WHERE user_id=?", (user_id,))


def _rows(db: Database, where: str, args: tuple) -> list[dict]:
    open_now = {r["token_hash"] for r in db.q("SELECT token_hash FROM sessions WHERE expires_at >= ?",
                                               (datetime.utcnow().isoformat(timespec="seconds"),))}
    rows = db.q(f"SELECT id, user_id, at, ip, device, ua, token_hash FROM logins WHERE {where} ORDER BY at DESC, id DESC", args)
    for r in rows:
        r["open"] = r.pop("token_hash") in open_now
    return rows


def summary(db: Database) -> dict[int, dict]:
    """Per user, last WINDOW_DAYS: sign-ins, different devices and IPs, devices open now, and a warning."""
    since = (datetime.utcnow() - timedelta(days=WINDOW_DAYS)).isoformat(timespec="seconds")
    out: dict[int, dict] = {}
    for r in _rows(db, "at >= ?", (since,)):
        s = out.setdefault(r["user_id"], {"logins": 0, "devices": set(), "ips": set(), "open": set(), "last_ip": r["ip"],
                                          "last_device": r["device"]})
        s["logins"] += 1
        s["devices"].add(r["device"])
        s["ips"].add(r["ip"])
        if r["open"]:
            s["open"].add(r["id"])
    for s in out.values():
        s["devices"], s["ips"], s["open"] = len(s["devices"]), len(s["ips"]), len(s["open"])
        s["shared"] = s["devices"] >= SHARE_DEVICES or s["open"] >= SHARE_OPEN
    return out


def for_user(db: Database, user_id: int, limit: int = 50) -> list[dict]:
    return _rows(db, "user_id=?", (user_id,))[:limit]
