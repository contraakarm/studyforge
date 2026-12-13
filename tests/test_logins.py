"""Login log: IP + device per sign-in, shown to admins to spot shared accounts."""
import pytest
from fastapi.testclient import TestClient

from core.logins import client_ip, device_name

IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1"
WIN_CHROME = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
WIN_EDGE = WIN_CHROME + " Edg/124.0"
ANDROID = "Mozilla/5.0 (Linux; Android 14; SM-S911B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Mobile Safari/537.36"
MAC_FF = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14.4; rv:125.0) Gecko/20100101 Firefox/125.0"


@pytest.mark.parametrize("ua,want", [(IPHONE, "iPhone · Safari"), (WIN_CHROME, "Windows · Chrome"), (WIN_EDGE, "Windows · Edge"),
                                     (ANDROID, "Android telefon · Chrome"), (MAC_FF, "Mac · Firefox"), ("", "Bilinmeyen cihaz")])
def test_device_name(ua, want):
    assert device_name(ua) == want


def test_client_ip():
    assert client_ip({"x-forwarded-for": "88.1.2.3, 10.0.0.1"}, "10.0.0.9", True) == "88.1.2.3"
    assert client_ip({"cf-connecting-ip": "2a02:e0::1", "x-forwarded-for": "1.1.1.1"}, "10.0.0.9", True) == "2a02:e0::1"
    assert client_ip({"x-forwarded-for": "88.1.2.3"}, "127.0.0.1", False) == "127.0.0.1"   # locally the header is not trusted
    assert client_ip({"x-forwarded-for": "<script>"}, "", True) == ""


def _sign_in(app, ua, ip):
    m = TestClient(app, headers={"user-agent": ua})
    r = m.post("/api/auth/login", json={"username": "ali", "password": "ali-pass-1"}, headers={"x-forwarded-for": ip})
    assert r.status_code == 200
    return m


def test_admin_sees_devices_and_sharing_warning(client, monkeypatch):
    import backend.api as api
    uid = client.post("/api/admin/users", json={"username": "ali", "password": "ali-pass-1"}).json()["id"]
    phone = _sign_in(client.app, IPHONE, "88.1.1.1")
    _sign_in(client.app, WIN_CHROME, "88.1.1.2")
    s = {u["username"]: u["logins"] for u in client.get("/api/admin/users").json()}["ali"]
    assert (s["logins"], s["devices"], s["open"], s["shared"]) == (2, 2, 2, False)   # phone + laptop is normal

    _sign_in(client.app, ANDROID, "31.5.5.5")
    s = {u["username"]: u["logins"] for u in client.get("/api/admin/users").json()}["ali"]
    assert s["devices"] == 3 and s["shared"] and s["last_device"] == "Android telefon · Chrome"

    rows = client.get(f"/api/admin/users/{uid}/logins").json()
    assert [r["device"] for r in rows] == ["Android telefon · Chrome", "Windows · Chrome", "iPhone · Safari"]
    assert all(r["open"] for r in rows)
    phone.post("/api/auth/logout")
    rows = client.get(f"/api/admin/users/{uid}/logins").json()
    assert [r["open"] for r in rows] == [True, True, False]

    assert phone.get(f"/api/admin/users/{uid}/logins").status_code == 401         # logged out
    member = _sign_in(client.app, IPHONE, "88.1.1.1")
    assert member.get(f"/api/admin/users/{uid}/logins").status_code == 403         # members can't see it

    client.delete(f"/api/admin/users/{uid}")
    assert client.get(f"/api/admin/users/{uid}/logins").json() == []


def test_admin_panel_has_device_column(client):
    js = client.get("/static/auth.js").text
    assert "Cihaz / IP" in js and "/logins`" in js
