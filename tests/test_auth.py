"""Login, first-run admin setup and the admin panel."""
from core.auth import hash_password, verify_password


def test_password_hashing():
    h = hash_password("s3cret!!")
    assert h.startswith("pbkdf2_sha256$") and "s3cret" not in h
    assert verify_password("s3cret!!", h) and not verify_password("wrong", h)
    assert hash_password("same") != hash_password("same")  # salted


def test_everything_locked_until_setup(raw_client):
    c = raw_client
    assert c.get("/api/health").status_code == 200
    assert c.get("/api/auth/status").json() == {"needs_setup": True, "user": None}
    for path in ("/api/library", "/api/flashcards", "/api/problems", "/api/admin/users"):
        assert c.get(path).status_code == 401, path
    assert c.get("/static/index.html").status_code == 200  # login screen itself is served
    assert c.post("/api/auth/setup", json={"username": "ab", "password": "123456"}).status_code == 400
    assert c.post("/api/auth/setup", json={"username": "boss", "password": "123"}).status_code == 400
    r = c.post("/api/auth/setup", json={"username": "boss", "password": "boss-pass"})
    assert r.status_code == 200 and r.json()["user"]["role"] == "admin"
    assert c.get("/api/library").status_code == 200
    assert c.post("/api/auth/setup", json={"username": "x2", "password": "123456"}).status_code == 403


def test_admin_manages_members(client):
    c = client
    r = c.post("/api/admin/users", json={"username": "ayse", "password": "ayse-pass", "display_name": "Ayşe"})
    assert r.status_code == 200, r.text
    uid = r.json()["id"]
    assert c.post("/api/admin/users", json={"username": "AYSE", "password": "xxxxxx"}).status_code == 400  # duplicate
    names = [u["username"] for u in c.get("/api/admin/users").json()]
    assert names == ["admin", "ayse"]

    # member logs in from another "device" (fresh cookie jar)
    from fastapi.testclient import TestClient
    m = TestClient(c.app)
    assert m.post("/api/auth/login", json={"username": "ayse", "password": "nope"}).status_code == 401
    assert m.post("/api/auth/login", json={"username": "ayse", "password": "ayse-pass"}).status_code == 200
    assert m.get("/api/library").status_code == 200
    assert m.get("/api/admin/users").status_code == 403          # members can't open the admin panel

    # freeze -> session revoked and login refused
    assert c.patch(f"/api/admin/users/{uid}", json={"active": False}).json()["active"] == 0
    assert m.get("/api/library").status_code == 401
    assert "donduruldu" in m.post("/api/auth/login", json={"username": "ayse", "password": "ayse-pass"}).json()["detail"]
    # unfreeze + reset password
    c.patch(f"/api/admin/users/{uid}", json={"active": True, "password": "new-pass-9"})
    assert m.post("/api/auth/login", json={"username": "ayse", "password": "ayse-pass"}).status_code == 401
    assert m.post("/api/auth/login", json={"username": "ayse", "password": "new-pass-9"}).status_code == 200
    # member changes own password
    assert m.post("/api/auth/password", json={"old": "new-pass-9", "new": "mine-123"}).status_code == 200
    # delete
    assert c.delete(f"/api/admin/users/{uid}").status_code == 200
    assert m.get("/api/library").status_code == 401


def test_admin_safety_rails(client):
    me = client.get("/api/auth/status").json()["user"]
    assert client.patch(f"/api/admin/users/{me['id']}", json={"active": False}).status_code == 400
    assert client.delete(f"/api/admin/users/{me['id']}").status_code == 400
    assert client.patch(f"/api/admin/users/{me['id']}", json={"role": "member"}).status_code == 400  # last admin


def test_logout_and_lockout(client):
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/library").status_code == 401
    for _ in range(5):
        client.post("/api/auth/login", json={"username": "admin", "password": "bad"})
    r = client.post("/api/auth/login", json={"username": "admin", "password": "admin-pass-1"})
    assert r.status_code == 401 and "Çok fazla" in r.json()["detail"]


def _member(client, name="uye1", pw="uye-pass-1"):
    r = client.post("/api/admin/users", json={"username": name, "password": pw})
    assert r.status_code == 200, r.text
    from fastapi.testclient import TestClient
    m = TestClient(client.app)
    assert m.post("/api/auth/login", json={"username": name.upper(), "password": pw}).status_code == 200  # case-insensitive
    return m


def test_members_read_but_cannot_edit_content(client):
    m = _member(client)
    lib = m.get("/api/library").json()
    tid = lib[0]["topics"][0]["id"]
    assert m.get(f"/api/topics/{tid}").status_code == 200
    for method, path, body in [("post", "/api/courses", {"name": "X"}), ("delete", f"/api/topics/{tid}", None),
                               ("post", "/api/import", {"json": "{}", "topic_id": tid}), ("post", "/api/reset-samples", None),
                               ("post", "/api/flashcards", {"topic_id": tid, "front": "q"})]:
        r = getattr(m, method)(path, **({"json": body} if body is not None else {}))
        assert r.status_code == 403, (path, r.status_code)
    # practice + exams still allowed
    assert m.post("/api/generate", json={"keys": ["math_quadratic"], "count": 1}).status_code == 200
    assert m.post("/api/exams", json={"count": 2, "minutes": 5}).status_code == 200


def test_progress_and_exams_are_per_member(client):
    m = _member(client)
    cards = client.get("/api/flashcards").json()
    cid = cards[0]["id"]
    assert client.post(f"/api/flashcards/{cid}/review", json={"grade": 2}).json()["box"] == 2
    assert client.post(f"/api/flashcards/{cid}/review", json={"grade": 2}).json()["box"] == 3
    mine = {c["id"]: c for c in client.get("/api/flashcards").json()}
    theirs = {c["id"]: c for c in m.get("/api/flashcards").json()}
    assert mine[cid]["box"] == 3 and mine[cid]["reviews"] == 2
    assert theirs[cid]["box"] == 1 and theirs[cid]["reviews"] == 0
    ex = client.post("/api/exams", json={"count": 2, "minutes": 5}).json()
    assert m.post(f"/api/exams/{ex['id']}/submit", json={"answers": {}}).status_code == 404  # not theirs
    client.post(f"/api/exams/{ex['id']}/submit", json={"answers": {}})
    assert len(client.get("/api/exams").json()) == 1
    assert m.get("/api/exams").json() == []
    # deleting the member removes their progress too
    uid = next(u["id"] for u in client.get("/api/admin/users").json() if u["username"] == "uye1")
    m.post(f"/api/flashcards/{cid}/review", json={"grade": 2})
    assert client.delete(f"/api/admin/users/{uid}").status_code == 200
    assert m.get("/api/library").status_code == 401
