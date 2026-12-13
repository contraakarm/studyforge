"""“One more question”: shared pool first (free), then the AI writes one and it is kept for the next student."""
import json

from core import vision
from tests.test_vision import _member, _Resp

NEW = {"level": "beginner", "title": "Box on a ramp", "question": "A 4 kg box … find its kinetic energy at 3 m/s.",
       "given": ["m = 4 kg", "v = 3 m/s"], "answer": "18 J",
       "steps": [{"text": "K = ½mv²", "latex": "K=\\tfrac12mv^2", "casio_expr": "0.5*4*3^2", "unit": "J"}]}


def _ai(monkeypatch, reply=NEW):
    calls = []

    def fake(req, timeout=0):
        calls.append(json.loads(req.data)["contents"][0]["parts"][0]["text"])
        return _Resp({"candidates": [{"content": {"parts": [{"text": json.dumps(reply)}]}}]})
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(vision.urllib.request, "urlopen", fake)
    return calls


def _lesson(c, key="work and kinetic energy"):
    lid = c.get("/api/lessons", params={"q": key}).json()["match"]["lesson"]["id"]
    return c.get(f"/api/lessons/{lid}").json()


def test_pool_first_then_ai_then_pool_again(client, monkeypatch):
    calls = _ai(monkeypatch)
    m = _member(client, "ayse")
    les = _lesson(m)
    tid, seen = les["topic_id"], [p["id"] for p in les["problems"]]
    beginners = [p["id"] for p in les["problems"] if p["level"] == "beginner"]

    # one beginner not seen yet → comes from the pool, no AI
    r = m.post("/api/problems/more", json={"topic_id": tid, "level": "beginner", "exclude": beginners[:1]}).json()
    assert r["source"] == "pool" and r["problem"]["id"] == beginners[1] and not calls

    # both seen → the AI writes one, at that level, and it is saved in the shared topic
    r = m.post("/api/problems/more", json={"topic_id": tid, "level": "Beginner", "exclude": seen})
    assert r.status_code == 200, r.text
    q = r.json()["problem"]
    assert r.json()["source"] == "ai" and q["level"] == "beginner" and q["answer_value"] == 18 and q["origin"] == "ai-more"
    assert len(calls) == 1 and "beginner" in calls[0] and "Work and Kinetic Energy" in calls[0]
    assert "Work at an angle" in calls[0]                       # the AI sees what exists so it doesn't repeat it

    # another student: the saved question comes from the pool, no new AI call
    b = _member(client, "bora")
    r = b.post("/api/problems/more", json={"topic_id": tid, "level": "beginner", "exclude": seen}).json()
    assert r["source"] == "pool" and r["problem"]["id"] == q["id"] and len(calls) == 1


def test_more_question_errors(client, monkeypatch):
    tid = _lesson(client)["topic_id"]
    assert client.post("/api/problems/more", json={"topic_id": tid, "level": "hard-ish"}).status_code == 400
    assert client.post("/api/problems/more", json={"topic_id": 999999, "level": "beginner"}).status_code == 404
    seen = [p["id"] for p in _lesson(client)["problems"]]
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    r = client.post("/api/problems/more", json={"topic_id": tid, "level": "advanced", "exclude": seen})
    assert r.status_code == 503                                  # pool empty and no AI key
    _ai(monkeypatch, dict(NEW, steps=[{"text": "think about it"}]))  # no numeric answer → not kept
    r = client.post("/api/problems/more", json={"topic_id": tid, "level": "advanced", "exclude": seen})
    assert r.status_code == 502
    assert not [p for p in client.get("/api/problems", params={"topic_id": tid}).json() if p["origin"] == "ai-more"]
