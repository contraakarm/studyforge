"""Whiteboard photo → which hand-written course lesson (week) it belongs to."""
import json

import pytest

from core import vision
from core.topic_match import catalog, keys, match
from tests.test_vision import FAKE, _png, _Resp


@pytest.mark.parametrize("text,course,want", [
    ("Work done by a constant force W = F d cos theta, kinetic energy, work-energy theorem", "", "work and kinetic energy"),
    ("İş ve kinetik enerji. W = F·d·cosθ, net iş kinetik enerjideki değişime eşittir", "", "work and kinetic energy"),
    ("Eğik atış: menzil, maksimum yükseklik, yatay ve düşey hız", "Physics 1", "motion in two dimensions"),
    ("Ideal gas law PV = nRT, Boyle's law, Charles law, partial pressures", "", "gases"),
    ("Chain rule d/dx f(g(x)), implicit differentiation dy/dx", "", "chain rule and implicit differentiation"),
    ("pH = -log[H+], strong acid, weak base, Ka Kb", "", "acids and bases"),
    ("Simple harmonic motion, period of a pendulum T = 2π √(L/g)", "", "oscillatory motion"),
    ("Enthalpy ΔH, Hess law, calorimetry q = mcΔT", "", "thermochemistry"),
])
def test_local_match_finds_the_week(text, course, want):
    assert match(text, course)["key"] == want


@pytest.mark.parametrize("text", ["", "meeting at 5pm, buy milk, call mom", "Ohm kanunu V = I R, direnç ve akım"])
def test_local_match_says_nothing_when_unsure(text):
    assert match(text) is None


def test_catalog_has_every_course():
    courses = {x["course"] for x in catalog()}
    assert {"Physics 1", "Calculus 1", "General Chemistry 1"} <= courses
    assert all(x["course"] == "Physics 1" for x in catalog("Physics 1"))
    assert "work and kinetic energy" in keys()


def _ai(monkeypatch, data):
    seen = {}

    def fake(req, timeout=0):
        seen["prompt"] = json.loads(req.data)["contents"][0]["parts"][0]["text"]
        return _Resp({"candidates": [{"content": {"parts": [{"text": json.dumps(data, ensure_ascii=False)}]}}]})
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(vision.urllib.request, "urlopen", fake)
    return seen


def _upload(c, course="Physics 1"):
    return c.post("/api/upload-images", files=[("files", ("tahta.png", _png(), "image/png"))],
                  data={"course": course}).json()


def test_ai_pick_links_photo_to_lesson(client, monkeypatch):
    seen = _ai(monkeypatch, dict(FAKE, topic="İş ve Enerji", pool_key="iş ve enerji", lesson_key="work and kinetic energy"))
    up = _upload(client)
    r = client.post(f"/api/topics/{up['topic_id']}/analyze").json()
    assert '"work and kinetic energy"' in seen["prompt"]                  # the AI is shown our lesson list
    assert r["lesson"]["key"] == "work and kinetic energy" and r["lesson"]["week"] == 6
    t = client.get(f"/api/topics/{up['topic_id']}").json()
    assert t["pool_key"] == "work and kinetic energy"
    assert t["lesson"]["title"].startswith("Work and Kinetic Energy")
    # "📖 Konu anlatımı" now opens the hand-written lesson; no AI lesson is generated
    found = client.get("/api/lessons", params={"q": t["pool_key"]}).json()
    assert found["match"]["lesson"]["id"] == t["lesson"]["id"]


def test_wrong_ai_pick_falls_back_to_local_match(client, monkeypatch):
    _ai(monkeypatch, dict(FAKE, topic="Eğik atış", pool_key="eğik atış", lesson_key="made up lesson",
                          summary="Projectile motion: range, maximum height, horizontal and vertical velocity components.",
                          items=[{"photo": 1, "kind": "equation", "title": "Range", "latex": "R = \\frac{v_0^2 \\sin 2\\theta}{g}",
                                  "body": "projectile range"}]))
    up = _upload(client)
    r = client.post(f"/api/topics/{up['topic_id']}/analyze").json()
    assert r["lesson"]["key"] == "motion in two dimensions"


def test_unknown_topic_keeps_ai_name(client, monkeypatch):
    _ai(monkeypatch, dict(FAKE, lesson_key=""))                         # Ohm's law is not a Physics 1 week
    up = _upload(client, "Fizik")
    r = client.post(f"/api/topics/{up['topic_id']}/analyze").json()
    assert r["lesson"] is None
    t = client.get(f"/api/topics/{up['topic_id']}").json()
    assert t["pool_key"] == "ohm kanunu" and t["lesson"] is None


def test_free_reader_also_finds_the_lesson(client):
    up = _upload(client)
    sid = up["pages"][0]["slide_id"]
    text = "Ideal gas law\nPV = nRT\nBoyle's law and Charles law\nDalton partial pressures"
    r = client.post(f"/api/topics/{up['topic_id']}/ocr", json={"texts": {str(sid): text}, "conf": {str(sid): 90}}).json()
    assert r["lesson"]["key"] == "gases"
    assert client.get(f"/api/topics/{up['topic_id']}").json()["lesson"]["key"] == "gases"
