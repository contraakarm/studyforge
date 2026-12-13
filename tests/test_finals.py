"""Final prep: final topics per course, readiness per topic, and mock exams spread over the final topics."""
from collections import Counter

from core.finals import FINALS


def _course(client, name):
    return next(c for c in client.get("/api/finals").json() if c["course"] == name)


def test_physics_final_topics_and_others(client):
    phys = _course(client, "Physics 1")
    assert phys["known"] and "7-11" in phys["note"]
    final = [t["key"] for t in phys["topics"] if t["in_final"]]
    assert sorted(final) == sorted(FINALS["Physics 1"]["topics"])
    assert not next(t for t in phys["topics"] if t["key"] == "oscillatory motion")["in_final"]
    assert phys["ready"] == 0 and phys["weakest"] in final
    chem = _course(client, "General Chemistry 1")
    assert not chem["known"] and all(t["in_final"] for t in chem["topics"])


def test_readiness_counts_lesson_and_exam_answers(client):
    phys = _course(client, "Physics 1")
    t = next(x for x in phys["topics"] if x["key"] == "linear momentum and collisions")
    les = client.get(f"/api/lessons/{t['lesson_id']}").json()
    p1, p2 = les["problems"][0], les["problems"][1]
    r = client.post("/api/study-sessions", json={"lesson_id": les["id"], "problem_id": p1["id"], "correct": True,
                                                 "steps_total": 2, "steps_ok": 2, "hints": 0, "seconds": 60})
    assert r.status_code == 200, r.text
    ex = client.post("/api/exams", json={"topic_ids": [t["topic_id"]], "count": 40}).json()
    ans = {str(q["id"]): "" for q in ex["questions"]}
    right = next(p for p in client.get("/api/problems", params={"topic_id": t["topic_id"]}).json()
                 if p["id"] == p2["id"])
    ans[str(p2["id"])] = str(right["answer_value"])
    client.post(f"/api/exams/{ex['id']}/submit", json={"answers": ans})
    t2 = next(x for x in _course(client, "Physics 1")["topics"] if x["key"] == t["key"])
    assert t2["solved"] == 2 and t2["ready"] == round(200 / t2["questions"])


def test_mock_final_spreads_over_topics(client):
    final = [t for t in _course(client, "Physics 1")["topics"] if t["in_final"]]
    ex = client.post("/api/exams", json={"topic_ids": [t["topic_id"] for t in final], "count": 10, "spread": True,
                                         "title": "Physics 1 – Final denemesi"}).json()
    per = Counter(q["topic"] for q in ex["questions"])
    assert len(ex["questions"]) == 10 and len(per) == 5 and max(per.values()) == 2
    assert ex["title"] == "Physics 1 – Final denemesi"


def test_final_tab_is_on_the_page(client):
    assert 'data-tab="final"' in client.get("/static/index.html").text
    assert "openFinalTab" in client.get("/static/finals.js").text
