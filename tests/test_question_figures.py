"""Question figures (static/figures.js PQ) must point at real built-in questions, and the API must say which
lesson a question belongs to (pool_key) so the page can find its figure."""
import re
from pathlib import Path

from core.builtin_lessons import BUILTIN
from core.service import pool_key

JS = (Path(__file__).resolve().parents[1] / "static" / "figures.js").read_text()


def _pq():
    body = JS[JS.index("const PQ = {"):JS.index("// ================================================================== public API")]
    out, key = {}, None
    for line in body.splitlines():
        m = re.match(r'^  "([^"]+)": \{$', line)
        if m:
            key = m.group(1)
            out[key] = []
            continue
        m = re.match(r'^    "([^"]+)": \(\) =>', line)
        if m and key:
            out[key].append(m.group(1))
    return out


def test_every_figure_matches_a_question():
    titles = {pool_key(b["topic"]): {p["title"] for p in b["problems"]} for b in BUILTIN}
    pq = _pq()
    assert sum(len(v) for v in pq.values()) >= 25
    for key, names in pq.items():
        assert key in titles, key
        assert not set(names) - titles[key], (key, set(names) - titles[key])


def test_api_gives_pool_key_for_figures(client):
    phys = next(c for c in client.get("/api/finals").json() if c["course"] == "Physics 1")
    lid = next(t["lesson_id"] for t in phys["topics"] if t["key"] == "static equilibrium and elasticity")
    les = client.get(f"/api/lessons/{lid}").json()
    assert les["pool_key"] == "static equilibrium and elasticity"
    probs = client.get("/api/problems", params={"topic_id": les["topic_id"]}).json()
    assert probs and all(p["pool_key"] == les["pool_key"] for p in probs if not p.get("pool"))
    ex = client.post("/api/exams", json={"topic_ids": [les["topic_id"]], "count": 3}).json()
    assert all(q["pool_key"] == les["pool_key"] for q in ex["questions"])


def test_app_files_are_revalidated_after_deploys(client):
    assert client.get("/static/lessons.js").headers["cache-control"] == "no-cache"
    assert "cache-control" not in client.get("/static/vendor/katex/katex.min.js").headers
