"""Usage statistics: requests are counted per feature/topic, members' private topics stay anonymous."""
from fastapi.testclient import TestClient

from core import usage


def test_usage_counts_and_admin_only(client):
    c = client
    assert c.post("/api/admin/users", json={"username": "ali", "password": "ali-pass-1"}).status_code == 200
    m = TestClient(c.app)
    assert m.post("/api/auth/login", json={"username": "ali", "password": "ali-pass-1"}).status_code == 200
    lib = m.get("/api/library").json()
    tid = next(t["id"] for co in lib for t in co["topics"]) if isinstance(lib, list) else None
    if tid:
        m.get(f"/api/topics/{tid}")
        m.get(f"/api/topics/{tid}")
    m.get("/api/flashcards")
    m.get("/api/topics/999999")                       # 404 → not counted
    c.get("/api/library")                             # admin → excluded by default
    usage.flush()

    assert m.get("/api/admin/usage").status_code == 403
    d = c.get("/api/admin/usage?days=7").json()
    assert d["kpi"]["today"] == 1 and d["kpi"]["members"] == 1
    feats = {f["key"]: f["actions"] for f in d["features"]}
    assert feats["acilis"] == 1 and feats["kartlar"] == 1
    if tid:
        assert feats["konu"] == 2 and d["topics"][0]["views"] == 2
    assert sum(d["hours"]) == sum(feats.values()) == d["kpi"]["actions"]
    assert len(d["daily"]) == 7 and d["daily"][-1]["users"] == 1
    assert c.get("/api/admin/usage?admins=true").json()["kpi"]["today"] == 2


def test_classify():
    assert usage.classify("GET", "/api/lessons/5") == ("anlatim", 5)
    assert usage.classify("POST", "/api/exams/3/submit") == ("sinav_bitir", 0)
    assert usage.classify("GET", "/api/lessons") is None
    assert usage.classify("GET", "/api/admin/usage") is None
