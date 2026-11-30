"""End-to-end tests: parser, Casio converter, API, AI bridge, PDF exporter."""
import json
import math

import pytest

from core.casio import CasioError, convert
from parser import parse_document
from parser.latexify import to_latex


# ------------------------------------------------------------------ Casio fx-82MS
@pytest.mark.parametrize("expr,expected", [
    ("26/(50/100.09*56.08)*100", 92.808),
    ("sqrt(12^2+2*3.5*150)", 34.554),
    ("2*28*sin(40)/9.81", 3.6693),
    ("acos(-5/(sqrt(29)*sqrt(30)))", 99.7597),
    ("25/18.015*6.022e23", 8.3569e23),
    ("1.6e-19*2", 3.2e-19),
    ("(28*sin(40))^2/(2*9.81)", 16.510),
])
def test_casio_values(expr, expected):
    r = convert(expr)
    assert math.isclose(r["value"], expected, rel_tol=1e-4)
    assert r["keys"][-1] == "="


def test_casio_brackets_and_keys():
    keys = convert("26/(50/100.09*56.08)*100")["keys"]
    assert keys.count("(") == keys.count(")") == 1          # denominator kept in brackets
    assert convert("6.022e23")["keys"] == ["6", ".", "0", "2", "2", "EXP", "2", "3", "="]
    assert convert("1.6e-19")["keys"][3:5] == ["EXP", "(-)"]
    assert convert("-5+2")["keys"][0] == "(-)"
    assert convert("asin(0.5)")["keys"][:2] == ["SHIFT", "sin"]
    assert "x²" in convert("3^2")["keys"]
    assert convert("pi")["keys"][:2] == ["SHIFT", "EXP"]
    with pytest.raises(CasioError):
        convert("2*x+1")


# ------------------------------------------------------------------ LaTeX conversion
def test_latexify():
    assert to_latex("v = v₀ + at") == "v = v_{0} + at"
    assert to_latex("v = Δx/Δt") == r"v = \frac{\Delta x}{\Delta t}"
    assert to_latex("T = 2v₀ sin θ / g") == r"T = \frac{2v_{0} \sin \theta}{g}"
    assert r"\sqrt{Ax^{2} + Ay^{2}}" in to_latex("|A| = √(Ax² + Ay²)")


# ------------------------------------------------------------------ parser
def test_parse_physics_pdf(sample_pdfs):
    doc = parse_document(sample_pdfs[0])
    c = doc.counts
    assert doc.title == "Vectors & Kinematics"
    assert c["pages"] == 6 and c["equation"] >= 10 and c["definition"] >= 4 and c["example"] >= 1
    latex = [it.latex for p in doc.pages for it in p.items]
    assert "v = v_{0} + at" in latex
    assert any(r"\frac{v_{0}^{2} \sin 2\theta}{g}" in l for l in latex)
    assert len(doc.flashcards) >= 10
    assert "Projectile Motion" in doc.markdown  # MarkItDown output


def test_parse_chemistry_pdf(sample_pdfs):
    doc = parse_document(sample_pdfs[1])
    items = {(it.kind, it.title) for p in doc.pages for it in p.items}
    assert ("law", "Law of conservation of mass") in items
    assert ("definition", "Limiting reactant") in items
    assert ("equation", "Molarity") in items
    assert ("equation", "Percent yield") in items


def test_parse_markdown(tmp_path):
    md = tmp_path / "calc.md"
    md.write_text("# Derivatives\n\n- Derivative: the instantaneous rate of change of a function.\n"
                  "- Power rule: d/dx xⁿ = n·xⁿ⁻¹\n\n# Integrals\n\nExample 1: Find ∫ 2x dx.\n", encoding="utf-8")
    doc = parse_document(md)
    kinds = [it.kind for p in doc.pages for it in p.items]
    assert doc.counts["pages"] == 2 and "definition" in kinds and "example" in kinds


# ------------------------------------------------------------------ API
def test_library_seeded(client):
    lib = client.get("/api/library").json()
    names = [c["name"] for c in lib]
    assert {"Physics 1", "General Chemistry 1", "Calculus 1"} <= set(names)
    topics = [t["title"] for c in lib for t in c["topics"]]
    assert {"Vectors & Kinematics", "Stoichiometry", "Calculus Essentials"} <= set(topics)


def test_upload_pdf_and_search(client, sample_pdfs):
    with open(sample_pdfs[0], "rb") as fh:
        r = client.post("/api/upload", files={"file": ("phys.pdf", fh, "application/pdf")},
                        data={"course": "Physics 1", "title": "Uploaded Kinematics"})
    assert r.status_code == 200, r.text
    tid = r.json()["topic_id"]
    t = client.get(f"/api/topics/{tid}").json()
    assert t["title"] == "Uploaded Kinematics" and len(t["slides"]) == 6 and t["flashcard_count"] > 5
    hits = client.get("/api/search", params={"q": "projectile"}).json()
    assert any(h["topic_id"] == tid for h in hits)
    bad = client.post("/api/upload", files={"file": ("x.exe", b"MZ", "application/octet-stream")})
    assert bad.status_code == 400


def test_prompt_and_import_roundtrip(client):
    tid = client.get("/api/library").json()[0]["topics"][0]["id"]
    slide = client.get(f"/api/topics/{tid}").json()["slides"][1]
    p = client.get("/api/prompt", params={"topic_id": tid, "slide_id": slide["id"], "n": 3}).json()["prompt"]
    assert "casio_expr" in p and slide["title"] in p and "3 exam-style" in p
    # what a chat AI typically sends back: fenced JSON with single backslashes in LaTeX
    ai_reply = """Sure! Here is your pack:
```json
{"topic": "Vectors quiz",
 "flashcards": [{"front": "Range formula", "back_latex": "R = \\frac{v_0^2 \\sin 2\\theta}{g}", "back_text": "level ground"}],
 "problems": [{"title": "Hiker", "question": "A hiker walks 3.0 km east and 4.0 km north. Find the displacement.",
   "given": ["3.0 km E", "4.0 km N"], "answer": "5.0 km at 53.1°",
   "steps": [{"text": "Magnitude", "latex": "d=\\sqrt{3^2+4^2}", "casio_expr": "sqrt(3^2+4^2)", "unit": "km"},
             {"text": "Angle", "latex": "\\theta=\\tan^{-1}(4/3)", "casio_expr": "atan(4/3)", "unit": "°"}]}]}
```"""
    r = client.post("/api/import", json={"json": ai_reply, "topic_id": tid})
    assert r.status_code == 200, r.text
    assert r.json()["problems"] == 1 and r.json()["flashcards"] == 1
    probs = [x for x in client.get("/api/problems", params={"topic_id": tid}).json() if x["origin"] == "ai"]
    st = probs[0]["steps"]
    assert st[0]["result"] == "5" and st[1]["result"].startswith("53.13")
    assert st[0]["casio_keys"][0] == "√"
    cards = client.get("/api/flashcards", params={"topic_id": tid}).json()
    assert any(c["back_latex"].startswith("R = \\frac") for c in cards)
    assert client.post("/api/import", json={"json": "not json"}).status_code == 422


def test_import_creates_topic(client):
    pack = {"topic": "Limits", "flashcards": [{"front": "Limit definition", "back_text": "…"}], "problems": []}
    r = client.post("/api/import", json={"json": json.dumps(pack), "course": "Calculus 1"}).json()
    lib = client.get("/api/library").json()
    math_course = next(c for c in lib if c["name"] == "Calculus 1")
    assert any(t["id"] == r["topic_id"] and t["title"] == "Limits" for t in math_course["topics"])


def test_flashcard_review_leitner(client):
    card = client.get("/api/flashcards").json()[0]
    assert client.post(f"/api/flashcards/{card['id']}/review", json={"grade": 2}).json()["box"] == 2
    assert client.post(f"/api/flashcards/{card['id']}/review", json={"grade": 2}).json()["box"] == 3
    assert client.post(f"/api/flashcards/{card['id']}/review", json={"grade": 0}).json()["box"] == 1


def test_sample_problems_have_casio_steps(client):
    probs = client.get("/api/problems").json()
    from core.builtin_lessons import BUILTIN
    assert len(probs) == 12 + sum(len(l["problems"]) for l in BUILTIN)
    for p in probs:
        assert p["answer_value"] is not None, p["title"]
        for s in p["steps"]:
            if s.get("casio_expr"):
                assert s.get("casio_keys") and s.get("result") and not s.get("casio_error"), (p["title"], s)


def test_generators_all_valid():
    from core.generators import GENERATORS, generate
    for key in GENERATORS:
        for seed in range(25):
            p = generate([key], count=1, seed=seed)[0]
            assert p["question"] and p["answer"] and p["steps"]
            for s in p["steps"]:
                assert not s.get("casio_error"), (key, seed, s)
                if s.get("casio_expr"):
                    assert "ERROR" not in s["result"], (key, seed, s)


def test_generate_endpoint_and_subtopics(client):
    r = client.post("/api/generate", json={"course": "General Chemistry 1", "count": 6}).json()
    assert len(r["problems"]) == 6 and all(p["answer_value"] is not None for p in r["problems"])
    lib = client.get("/api/library").json()
    chem = next(c for c in lib if c["name"] == "General Chemistry 1")
    assert any(t["title"].startswith("Practice Generator") and t["problems"] == 6 for t in chem["topics"])
    assert client.post("/api/generate", json={"keys": ["nope"]}).status_code == 400
    tid = next(t["id"] for c in lib for t in c["topics"] if t["title"] == "Vectors & Kinematics")
    groups = client.get(f"/api/topics/{tid}/subtopics").json()
    assert len(groups) >= 4 and sum(len(g["items"]) for g in groups) >= 15


def test_exam_flow(client):
    ex = client.post("/api/exams", json={"courses": ["Physics 1", "Calculus 1"], "count": 6, "fresh": 2}).json()
    assert len(ex["questions"]) == 6 and ex["minutes"] == 30
    assert all("answer" not in q for q in ex["questions"])  # answers are not leaked
    probs = {p["id"]: p for p in client.get("/api/problems").json()}
    answers = {}
    for i, q in enumerate(ex["questions"]):
        v = probs[q["id"]]["answer_value"]
        answers[str(q["id"])] = f"{v * 1.01:.6g}" if i % 2 == 0 else "123456"
    res = client.post(f"/api/exams/{ex['id']}/submit", json={"answers": answers}).json()
    assert res["total"] == 6 and res["score"] == 3 and res["percent"] == 50
    assert all(r["steps"] for r in res["results"])
    assert client.get("/api/exams").json()[0]["score"] == 3
    assert client.post("/api/exams", json={"topic_ids": [99999]}).status_code == 400


def test_export_pdf(client):
    import pymupdf
    ids = [t["id"] for c in client.get("/api/library").json() for t in c["topics"]]
    for page, size in (("ipad", (600, 800)), ("a4", (595, 842))):
        r = client.post("/api/export", json={"topic_ids": ids, "page": page})
        assert r.status_code == 200, r.text
        pdf = client.get(r.json()["url"])
        assert pdf.headers["content-type"] == "application/pdf"
        doc = pymupdf.open(stream=pdf.content, filetype="pdf")
        assert doc.page_count >= 2
        assert tuple(round(v) for v in doc[0].rect[2:]) == size
        text = "".join(pg.get_text() for pg in doc)
        assert "Vectors & Kinematics" in text and "Stoichiometry" in text and "NOTES" in text
        assert len(doc[0].get_images()) >= 5  # formulas rendered as images
    assert client.post("/api/export", json={"topic_ids": []}).status_code == 400


def test_static_ui(client):
    html = client.get("/static/index.html").text
    assert "Soru Üretme İstemini Kopyala" in html and "katex.min.js" in html
    assert client.get("/static/vendor/katex/katex.min.js").status_code == 200
    assert client.get("/static/vendor/tailwind.js").status_code == 200
    assert client.get("/", follow_redirects=False).status_code in (302, 307)
