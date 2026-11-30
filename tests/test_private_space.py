"""Members upload into a private space: only they (not other members) see it; admin uploads stay shared."""
import io

from fastapi.testclient import TestClient


def _member(c, name):
    assert c.post("/api/admin/users", json={"username": name, "password": name + "-pass"}).status_code == 200
    m = TestClient(c.app)
    assert m.post("/api/auth/login", json={"username": name, "password": name + "-pass"}).status_code == 200
    return m


def _png():
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (40, 30), "white").save(buf, "PNG")
    return buf.getvalue()


def _topic_ids(client):
    return {t["id"] for c in client.get("/api/library").json() for t in c["topics"]}


def test_private_uploads(client):
    a, b = _member(client, "ayse"), _member(client, "bora")
    shared = _topic_ids(client)
    assert shared and _topic_ids(a) == shared

    # member uploads a note → own private topic
    r = a.post("/api/upload", files={"file": ("notlar.md", b"# Ohm\nV = I R\n", "text/markdown")},
               data={"course": "Elektrik Gizli"})
    assert r.status_code == 200, r.text
    tid = r.json()["topic_id"]
    r = a.post("/api/upload-images", files=[("files", ("tahta.png", _png(), "image/png"))], data={"course": "Elektrik Gizli"})
    assert r.status_code == 200, r.text
    pid, img = r.json()["topic_id"], r.json()["pages"][0]
    assert a.post(f"/api/topics/{pid}/ocr", json={"texts": {str(img["slide_id"]): "F = m a"}}).status_code == 200

    assert {tid, pid} <= _topic_ids(a)
    t = a.get(f"/api/topics/{tid}").json()
    assert t["mine"] and t["can_edit"]
    # other member and admin don't see it anywhere
    for other in (b, client):
        assert not ({tid, pid} & _topic_ids(other))
        assert other.get(f"/api/topics/{tid}").status_code == 404
        assert other.get(f"/api/topics/{tid}/markdown").status_code == 404
        assert other.get(f"/api/topics/{tid}/subtopics").status_code == 404
        assert other.get(img["url"]).status_code == 404
        assert not [x for x in other.get("/api/search", params={"q": "Ohm"}).json() if x["topic_id"] == tid]
        assert all(f["topic_id"] not in (tid, pid) for f in other.get("/api/flashcards").json())
        assert "Elektrik Gizli" not in [c["name"] for c in other.get("/api/library").json()]
        assert other.delete(f"/api/topics/{tid}").status_code == 404
        assert other.post(f"/api/topics/{pid}/ocr", json={"texts": {}}).status_code == 404
    assert a.get(img["url"]).status_code == 200

    # member can't touch shared content
    s_id = next(iter(shared))
    assert a.delete(f"/api/topics/{s_id}").status_code == 403
    assert a.patch(f"/api/topics/{s_id}", json={"title": "x"}).status_code == 403
    assert a.post("/api/flashcards", json={"topic_id": s_id, "front": "q"}).status_code == 403
    assert a.post("/api/import", json={"json": {"flashcards": [{"front": "q"}]}, "topic_id": s_id}).status_code == 403
    assert a.post("/api/courses", json={"name": "X"}).status_code == 403
    # ... but edits own
    assert a.patch(f"/api/topics/{tid}", json={"title": "Ohm kanunu"}).json()["title"] == "Ohm kanunu"
    assert a.post("/api/flashcards", json={"topic_id": tid, "front": "V?", "back_text": "IR"}).status_code == 200
    r = a.post("/api/import", json={"json": {"topic": "AI paket", "flashcards": [{"front": "q1"}]}})
    assert r.status_code == 200 and r.json()["topic_id"] not in _topic_ids(b)

    # generated practice goes to the member's own topic, even when a shared topic is passed
    r = a.post("/api/generate", json={"count": 2, "topic_id": s_id})
    assert r.status_code == 200, r.text
    gen_tid = r.json()["topic_id"]
    assert gen_tid != s_id and gen_tid not in _topic_ids(b) and gen_tid in _topic_ids(a)

    # admin uploads stay shared
    r = client.post("/api/upload", files={"file": ("ortak.md", b"# Ortak\nx\n", "text/markdown")}, data={"course": "Ortak"})
    assert r.json()["topic_id"] in _topic_ids(b)

    # deleting the member deletes their private content
    uid = next(u["id"] for u in client.get("/api/admin/users").json() if u["username"] == "ayse")
    assert client.delete(f"/api/admin/users/{uid}").status_code == 200
    db = client.app.state.db
    assert db.one("SELECT COUNT(*) n FROM topics WHERE owner_id=?", (uid,))["n"] == 0
    assert db.one("SELECT COUNT(*) n FROM images")["n"] == 0
    a.delete(f"/api/topics/{tid}")  # session gone → 401, nothing to assert beyond no crash


def test_member_deletes_own_topic(client):
    a = _member(client, "ayse")
    tid = a.post("/api/upload", files={"file": ("n.md", b"# A\nb\n", "text/markdown")}, data={"course": "C"}).json()["topic_id"]
    assert a.delete(f"/api/topics/{tid}").status_code == 200
    assert a.get(f"/api/topics/{tid}").status_code == 404


def test_member_upload_limits(client, monkeypatch):
    from core import limits
    monkeypatch.setattr(limits, "DOC_MB", 1)
    monkeypatch.setattr(limits, "UPLOADS_PER_DAY", 3)
    monkeypatch.setattr(limits, "PHOTOS_PER_UPLOAD", 2)
    a = _member(client, "ayse")
    big = b"# x\n" + b"a" * (1024 * 1024 + 10)
    r = a.post("/api/upload", files={"file": ("big.md", big, "text/markdown")}, data={"course": "C"})
    assert r.status_code == 413 and "en fazla 1 MB" in r.json()["detail"]
    assert client.post("/api/upload", files={"file": ("big.md", big, "text/markdown")}, data={"course": "C"}).status_code == 200
    r = a.post("/api/upload-images", files=[("files", (f"{i}.png", _png(), "image/png")) for i in range(3)])
    assert r.status_code == 400 and "en fazla 2" in r.json()["detail"]
    for i in range(3):
        r = a.post("/api/upload", files={"file": (f"n{i}.md", b"# A\nb\n", "text/markdown")}, data={"course": "C"})
        assert r.status_code == 200, r.text
    r = a.post("/api/upload", files={"file": ("n.md", b"# A\nb\n", "text/markdown")}, data={"course": "C"})
    assert r.status_code == 429 and "Günlük" in r.json()["detail"]
    u = a.get("/api/my-usage").json()
    assert u["limited"] and u["uploads_today"] == 3 and u["topics"] == 3
    assert client.get("/api/my-usage").json() == {"limited": False}
    ayse = next(x for x in client.get("/api/admin/users").json() if x["username"] == "ayse")
    assert ayse["usage"]["uploads_today"] == 3


def test_member_storage_quota(client, monkeypatch):
    from core import limits
    monkeypatch.setattr(limits, "QUOTA_MB", 0)
    a = _member(client, "ayse")
    r = a.post("/api/upload", files={"file": ("n.md", b"# A\nb\n", "text/markdown")}, data={"course": "C"})
    assert r.status_code in (413, 429) and "depolama" in r.json()["detail"].lower()
