"""Topic lessons: generated once, reused by everyone; guided-solve sessions are recorded."""
import json

from fastapi.testclient import TestClient

from core import vision

LESSON = {
    "title": "İş, Güç ve Enerji", "course": "Fizik", "intro": "Kuvvetin yol boyunca yaptığı iş.",
    "sections": [{"title": "İş", "text": "W = F d cos θ"}],
    "formulas": [{"name": "İş", "latex": "W = F d", "meaning": "W iş (J)"}, {"name": "Güç", "latex": "P = W/t", "meaning": ""}],
    "examples": [{"title": "Örnek", "question": "10 N, 2 m", "steps": [{"text": "W=Fd", "latex": "W=10\\cdot2"}], "answer": "20 J"}],
    "mistakes": ["Açıyı unutmak"],
    "problems": [
        {"level": "kolay", "title": "İş", "question": "5 N kuvvet 4 m → W?", "given": ["F=5 N"], "answer": "20 J",
         "steps": [{"text": "W = F·d", "latex": "W=Fd", "casio_expr": "5*4", "unit": "J", "hint": "Kuvvet çarpı yol"}]},
        {"level": "zor", "title": "Güç", "question": "200 J 4 s → P?", "answer": "50 W",
         "steps": [{"text": "Önce formülü yaz", "latex": "P=W/t"}, {"text": "Böl", "casio_expr": "200/4", "unit": "W"}]},
    ],
}


class _Resp:
    status = 200

    def __init__(self, d):
        self._d = json.dumps(d).encode()

    def read(self):
        return self._d

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _member(c, name):
    c.post("/api/admin/users", json={"username": name, "password": name + "-pass"})
    m = TestClient(c.app)
    m.post("/api/auth/login", json={"username": name, "password": name + "-pass"})
    return m


def test_lesson_made_once_then_reused(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    calls = []

    def fake(req, timeout=0):
        if "models?" in req.full_url:
            return _Resp({"models": []})
        calls.append(1)
        return _Resp({"candidates": [{"content": {"parts": [{"text": json.dumps(LESSON, ensure_ascii=False)}]}}]})
    monkeypatch.setattr(vision.urllib.request, "urlopen", fake)
    a, b = _member(client, "ayse"), _member(client, "bora")

    r = a.post("/api/lessons", json={"topic": "iş güç enerji"})
    assert r.status_code == 200, r.text
    lid = r.json()["id"]
    assert r.json()["reused"] is False and len(calls) == 1
    r = b.post("/api/lessons", json={"topic": "İŞ GÜÇ ENERJİ!"})           # same topic, other spelling
    assert r.json() == {"id": lid, "reused": True} and len(calls) == 1   # no second AI call

    les = b.get(f"/api/lessons/{lid}").json()
    assert les["title"] == "İş, Güç ve Enerji" and len(les["formulas"]) == 2 and les["mistakes"] == ["Açıyı unutmak"]
    assert [p["level"] for p in les["problems"]] == ["beginner", "advanced"]
    p1 = les["problems"][0]
    assert p1["steps"][0]["value"] == 20 and p1["steps"][0]["hint"] == "Kuvvet çarpı yol"
    assert b.get("/api/lessons").json()["lessons"][0]["id"] == lid
    # the lesson's questions are shared: they show up in practice for everyone
    assert any(p["id"] == p1["id"] for p in b.get("/api/problems").json())

    # guided solving is recorded
    for who, ok in ((a, [True]), (b, [False]), (b, [False])):
        r = who.post("/api/study-sessions", json={"problem_id": p1["id"], "correct": ok[0], "seconds": 40,
                                                  "steps": [{"ok": ok[0], "hint": not ok[0], "tries": 2}]})
        assert r.status_code == 200, r.text
    st = a.get(f"/api/lessons/{lid}").json()["stats"]
    assert st["learners"] == 2 and st["sessions"] == 3 and st["success"] == 33
    assert st["hard"][0]["problem_id"] == p1["id"] and st["hard"][0]["step"] == 1
    mine = b.get("/api/study-sessions/mine").json()
    assert mine["summary"]["solved"] == 2 and mine["recent"][0]["topic"] == "İş, Güç ve Enerji"

    # admin sees each member; members can't
    assert a.get("/api/admin/study").status_code == 403
    rows = {r["username"]: r for r in client.get("/api/admin/study").json()}
    assert rows["bora"]["solved"] == 2 and rows["bora"]["top_topics"][0]["topic"] == "İş, Güç ve Enerji"
    assert a.delete(f"/api/lessons/{lid}").status_code == 403
    assert client.delete(f"/api/lessons/{lid}").status_code == 200
    assert client.get(f"/api/lessons/{lid}").status_code == 404


def test_lesson_needs_a_topic_and_respects_limits(client, monkeypatch):
    from core import limits
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setattr(limits, "AI_PER_DAY", 0)
    a = _member(client, "ayse")
    assert a.post("/api/lessons", json={"topic": " "}).status_code == 400
    r = a.post("/api/lessons", json={"topic": "eğik atış"})
    assert r.status_code == 429 and "kendi ücretsiz anahtarını" in r.json()["detail"]
    assert a.post("/api/study-sessions", json={"problem_id": 999999}).status_code == 404


def test_builtin_linear_momentum_seeded_once(client):
    from core import builtin_lessons
    ls = client.get("/api/lessons").json()["lessons"]
    lm = [l for l in ls if "Linear Momentum" in l["title"]]
    assert len(lm) == 1
    d = client.get(f"/api/lessons/{lm[0]['id']}").json()
    les = d.get("lesson", d)
    assert len(les["problems"]) == 6
    lib = client.get("/api/library").json()
    assert "Linear Momentum" in str(lib)
    builtin_lessons.seed(client.app.state.db) if hasattr(client.app.state, "db") else None
    ls2 = client.get("/api/lessons").json()["lessons"]
    assert len([l for l in ls2 if "Linear Momentum" in l["title"]]) == 1


def test_builtin_sync_updates_text_and_adds_questions(client):
    import copy
    from core import builtin_lessons, lessons
    from core.service import pool_key
    db = client.app.state.db if hasattr(client.app.state, "db") else None
    if db is None:
        return
    les = copy.deepcopy(builtin_lessons.BUILTIN[0])
    row = db.one("SELECT id FROM lessons WHERE pool_key=?", (pool_key(les["topic"]),))
    before = len(client.get(f"/api/lessons/{row['id']}").json()["problems"])
    les["sections"] = les["sections"] + [{"title": "New part", "text": "x"}]
    les["problems"] = les["problems"] + [dict(les["problems"][0], title="Brand new question")]
    assert lessons.sync(db, row["id"], les)
    d = client.get(f"/api/lessons/{row['id']}").json()
    assert d["sections"][-1]["title"] == "New part" and len(d["problems"]) == before + 1
    assert not lessons.sync(db, row["id"], les)  # second run: nothing to do
