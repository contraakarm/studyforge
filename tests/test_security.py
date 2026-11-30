"""Hardening: login lockout, security headers, hidden API docs online, session clean-up, member limits."""
from fastapi.testclient import TestClient

from core import auth


def test_lockout_grows_after_repeated_failures(client, monkeypatch):
    now = [1_000_000.0]
    monkeypatch.setattr(auth.time, "time", lambda: now[0])
    b = TestClient(client.app)
    for _ in range(auth.MAX_FAILS):
        assert b.post("/api/auth/login", json={"username": "admin", "password": "wrong"}).status_code == 401
    r = b.post("/api/auth/login", json={"username": "admin", "password": "admin-pass-1"})
    assert r.status_code == 401 and "deneme" in r.json()["detail"]  # locked even with the right password
    assert b.post("/api/auth/login", json={"username": " ADMIN", "password": "x"}).status_code == 401
    now[0] += 61
    assert b.post("/api/auth/login", json={"username": "admin", "password": "wrong"}).status_code == 401
    now[0] += 61  # second lock is 2 minutes, so still locked
    assert "deneme" in b.post("/api/auth/login", json={"username": "admin", "password": "admin-pass-1"}).json()["detail"]
    now[0] += 120
    assert b.post("/api/auth/login", json={"username": "admin", "password": "admin-pass-1"}).status_code == 200
    assert "admin" not in auth._fails  # success clears the counter


def test_security_headers(client):
    for path in ("/static/index.html", "/api/library"):
        h = client.get(path).headers
        assert h["x-content-type-options"] == "nosniff" and h["x-frame-options"] == "DENY", path
        assert "frame-ancestors 'none'" in h["content-security-policy"]
    assert client.get("/api/library").headers["cache-control"] == "no-store"
    anon = TestClient(client.app)
    assert anon.get("/api/library").headers["x-frame-options"] == "DENY"  # also on 401 replies


def test_api_docs_hidden_online(tmp_path, monkeypatch):
    import backend.api as api
    monkeypatch.setattr(api, "WEB", True)
    monkeypatch.setenv("STUDYFORGE_DATA", str(tmp_path / "data"))
    c = TestClient(api.create_app(tmp_path / "w.sqlite3"))
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert c.get(path).status_code in (401, 404), path
    assert "strict-transport-security" in c.get("/static/index.html").headers


def test_password_change_signs_out_other_devices(client):
    other = TestClient(client.app)
    assert other.post("/api/auth/login", json={"username": "admin", "password": "admin-pass-1"}).status_code == 200
    assert other.get("/api/library").status_code == 200
    r = client.post("/api/auth/password", json={"old": "admin-pass-1", "new": "admin-pass-2"})
    assert r.status_code == 200, r.text
    assert client.get("/api/library").status_code == 200      # this browser stays signed in
    assert other.get("/api/library").status_code == 401       # the other one is signed out
    assert client.post("/api/auth/password", json={"old": "admin-pass-2", "new": "short"}).status_code == 400


def test_member_cannot_flood_exam_questions(client):
    assert client.post("/api/admin/users", json={"username": "uye", "password": "uye-pass-1"}).status_code == 200
    m = TestClient(client.app)
    m.post("/api/auth/login", json={"username": "uye", "password": "uye-pass-1"})
    before = len(client.get("/api/problems").json())
    assert m.post("/api/exams", json={"fresh": 5000, "count": 1}).status_code == 200
    assert len(client.get("/api/problems").json()) - before <= 40
