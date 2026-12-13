"""AI-written questions are kept only when the written answer agrees with what their own steps compute."""
import json

import pytest

from core import vision
from core.builtin_lessons import BUILTIN
from core.casio import enrich_steps
from core.service import answer_ok, final_value
from tests.test_more_question import _ai, _lesson, NEW
from tests.test_vision import FAKE, _png, _Resp


@pytest.mark.parametrize("answer,value,ok", [
    ("18 J", 18, True), ("≈ 6.32 m/s", 6.3246, True), ("3.98 × 10⁻¹⁹ J", 3.98e-19, True), ("2/3 ≈ 0.667", 0.6667, True),
    ("4.5 mm", 0.0045, True), ("≈ 29.8 % left", 0.2983, True), ("ΔH = −110.5 kJ", -110.5, True), ("30,000 m²", 30000, True),
    ("Yes, it clears the wall", 7.95, True),                 # no number to compare → can't judge, keep
    ("18 J", 25, False), ("≈ 6.32 m/s", 9.1, False), ("2.5 × 10⁻⁴ m³/s", 4e-4, False),
])
def test_answer_ok(answer, value, ok):
    assert answer_ok(answer, value) is ok


def test_every_builtin_answer_matches_its_steps():
    for les in BUILTIN:
        for p in les["problems"]:
            v = final_value(enrich_steps(p["steps"], p.get("angle_mode", "Deg")), p.get("angle_mode", "Deg"))[0]
            assert answer_ok(p["answer"], v), (les["topic"], p["title"], p["answer"], v)


def test_wrong_ai_answer_is_not_kept_for_one_more(client, monkeypatch):
    _ai(monkeypatch, dict(NEW, answer="25 J"))              # steps compute 18 J
    les = _lesson(client)
    r = client.post("/api/problems/more", json={"topic_id": les["topic_id"], "level": "beginner",
                                                "exclude": [p["id"] for p in les["problems"]]})
    assert r.status_code == 502 and "uyuşmadı" in r.json()["detail"]
    assert not [p for p in client.get("/api/problems", params={"topic_id": les["topic_id"]}).json()
                if p["origin"] == "ai-more"]


def test_wrong_photo_questions_are_dropped(client, monkeypatch):
    bad = dict(FAKE["problems"][0], title="Wrong", answer="5 A")   # 12/4 = 3 A
    data = dict(FAKE, problems=[FAKE["problems"][0], bad])
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(vision.urllib.request, "urlopen", lambda req, timeout=0: _Resp(
        {"candidates": [{"content": {"parts": [{"text": json.dumps(data)}]}}]}))
    up = client.post("/api/upload-images", files=[("files", ("a.png", _png(), "image/png"))]).json()
    r = client.post(f"/api/topics/{up['topic_id']}/analyze").json()
    assert r["counts"]["problems"] == 1 and r["counts"]["rejected"] == 1
    assert [p["title"] for p in client.get("/api/problems", params={"topic_id": up["topic_id"]}).json()] == ["Akım"]


def test_wrong_ai_bridge_question_is_skipped_with_a_warning(client):
    step = {"text": "x", "casio_expr": "2*3", "unit": ""}
    pack = {"topic": "Check", "problems": [{"title": "Right", "question": "q?", "answer": "6", "steps": [step]},
                                           {"title": "Wrong", "question": "q?", "answer": "7.5", "steps": [step]}]}
    r = client.post("/api/import", json={"json": json.dumps(pack)}).json()
    assert r["problems"] == 1 and any("Wrong" in w and "uyuşmuyor" in w for w in r["warnings"])
