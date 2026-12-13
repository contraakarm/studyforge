"""Question levels: Beginner / Intermediate / Advanced everywhere (lessons, practice, exams, generators)."""
import json
import re
from collections import Counter

import pytest

from core.builtin_lessons import BUILTIN
from core.casio import convert
from core.db import Database
from core.generators import GENERATORS, GEN_LEVEL, generate
from core.levels import LEVELS, norm


@pytest.mark.parametrize("raw,want", [("Kolay", "beginner"), ("orta", "intermediate"), ("ZOR", "advanced"),
                                      ("easy", "beginner"), ("Advanced", "advanced"), ("??", None), (None, None)])
def test_norm(raw, want):
    assert norm(raw) == want


@pytest.mark.parametrize("les", BUILTIN, ids=lambda x: x["topic"])
def test_every_week_has_two_questions_per_level(les):
    c = Counter(norm(p["level"]) for p in les["problems"])
    assert [c[k] for k in LEVELS] == [2, 2, 2] or all(c[k] >= 2 for k in LEVELS)
    titles = [p["title"] for p in les["problems"]]
    assert len(titles) == len(set(titles))            # sync matches questions by title


@pytest.mark.parametrize("les", BUILTIN, ids=lambda x: x["topic"])
def test_every_calculator_step_evaluates(les):
    for p in les["problems"]:
        for st in p["steps"]:
            if st.get("casio_expr"):
                v = convert(st["casio_expr"], p.get("angle_mode", "Deg"))["value"]
                assert v == v, (p["title"], st["casio_expr"])  # not NaN


def test_every_generator_has_a_level():
    assert set(GEN_LEVEL) == set(GENERATORS) and set(GEN_LEVEL.values()) <= set(LEVELS)
    probs = generate(course="Physics 1", count=6, seed=1, levels=["advanced"])
    assert probs and all(p["level"] == "advanced" for p in probs)


def _lesson(client, key):
    return client.get("/api/lessons", params={"q": key}).json()["match"]["lesson"]["id"]


def test_lesson_questions_come_beginner_first(client):
    probs = client.get(f"/api/lessons/{_lesson(client, 'work and kinetic energy')}").json()["problems"]
    levels = [p["level"] for p in probs]
    assert levels == sorted(levels, key=LEVELS.index) and Counter(levels) == {"beginner": 2, "intermediate": 2, "advanced": 2}


def test_practice_and_exam_by_level(client):
    topic = client.get(f"/api/lessons/{_lesson(client, 'gases')}").json()["topic_id"]
    probs = client.get("/api/problems", params={"topic_id": topic}).json()
    assert all(p["level"] in LEVELS for p in probs)
    ex = client.post("/api/exams", json={"topic_ids": [topic], "levels": ["Advanced"], "count": 10}).json()
    by_id = {p["id"]: p["level"] for p in probs}
    assert ex["questions"] and all(by_id[q["id"]] == "advanced" and q["level"] == "advanced" for q in ex["questions"])
    r = client.post("/api/generate", json={"course": "General Chemistry 1", "levels": ["beginner"], "count": 3}).json()
    assert all(p["level"] == "beginner" for p in r["problems"])


def test_old_level_names_are_migrated(tmp_path):
    path = tmp_path / "old.sqlite3"
    db = Database(path)
    cid = db.get_or_create_course("Physics 1", "🧲")
    tid = db.create_topic(cid, "Old photo", "x", "", "", origin="photo", owner_id=None)
    with db.tx() as c:
        c.execute("UPDATE topics SET level='zor' WHERE id=?", (tid,))
        c.execute("INSERT INTO problems(topic_id, question, origin) VALUES (?, 'q?', 'ai-photo')", (tid,))
    db.close()
    db = Database(path)                                  # next start runs the migration
    assert db.one("SELECT level FROM topics WHERE id=?", (tid,))["level"] == "advanced"
    assert db.one("SELECT level FROM problems WHERE topic_id=?", (tid,))["level"] == "advanced"


def test_ui_shows_new_level_names(client):
    js = client.get("/static/app.js").text
    assert re.search(r"Beginner.*Intermediate.*Advanced", js) and "probLevels" in client.get("/static/index.html").text


@pytest.mark.parametrize("n,want", [(0, "beginner"), (1, "beginner"), (2, "intermediate"), (3, "intermediate"),
                                    (4, "advanced"), (6, "advanced")])
def test_guess_from_step_count(n, want):
    from core.levels import guess
    assert guess([{"text": f"step {i}"} for i in range(n)]) == want


def test_ai_bridge_asks_for_levels_and_keeps_or_guesses_them(client):
    import json
    tid = client.get("/api/library").json()[0]["topics"][0]["id"]
    prompt = client.get("/api/prompt", params={"topic_id": tid, "n": 3}).json()["prompt"]
    assert '"level": "beginner|intermediate|advanced"' in prompt and "advanced = " in prompt
    step = {"text": "x", "casio_expr": "2*3", "unit": ""}
    pack = {"topic": "Levels pack", "problems": [
        {"title": "Given level", "question": "q1?", "level": "Advanced", "steps": [step]},
        {"title": "Old Turkish", "question": "q2?", "level": "kolay", "steps": [step] * 4},
        {"title": "No level, 1 step", "question": "q3?", "steps": [step]},
        {"title": "No level, 5 steps", "question": "q4?", "steps": [step] * 5}]}
    r = client.post("/api/import", json={"json": json.dumps(pack)}).json()
    got = {p["title"]: p["level"] for p in client.get("/api/problems", params={"topic_id": r["topic_id"]}).json()}
    assert got == {"Given level": "advanced", "Old Turkish": "beginner",
                   "No level, 1 step": "beginner", "No level, 5 steps": "advanced"}


def test_old_questions_without_level_are_judged_by_length(client):
    from core.service import problem_row
    row = {"given_json": "[]", "steps_json": json.dumps([{"text": "a"}, {"text": "b"}, {"text": "c"}, {"text": "d"}]),
           "angle_mode": "Deg", "level": None}
    assert problem_row(row)["level"] == "advanced"
