"""AI photo reading (Gemini mocked), shared pool, and the OCR junk filter."""
import io
import json

from fastapi.testclient import TestClient

from core import limits, vision
from core.service import ocr_junk, pool_key

FAKE = {
    "topic": "Ohm Kanunu", "pool_key": "Ohm kanunu", "level": "orta", "level_reason": "İki adımlı devre soruları.",
    "summary": "Akım, gerilim ve direnç ilişkisi.",
    "pages": [{"photo": 1, "title": "Ohm kanunu", "text": "V = I R"}],
    "items": [{"photo": 1, "kind": "equation", "title": "Ohm kanunu", "latex": "V = I R", "body": "V gerilim"},
              {"photo": 1, "kind": "definition", "title": "Direnç", "latex": "", "body": "Akıma karşı koyma"}],
    "flashcards": [{"front": "Ohm kanunu?", "back_latex": "V=IR", "back_text": ""}],
    "problems": [{"title": "Akım", "question": "12 V, 4 Ω → I?", "given": ["V=12 V", "R=4 Ω"], "answer": "3 A",
                  "steps": [{"text": "I = V/R", "latex": "I=V/R", "casio_expr": "12/4", "unit": "A"}]}],
}


class _Resp:
    status = 200

    def __init__(self, data):
        self._d = json.dumps(data).encode()

    def read(self):
        return self._d

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _fake_urlopen(req, timeout=0):
    body = json.loads(req.data)
    assert any("inline_data" in p for p in body["contents"][0]["parts"])
    return _Resp({"candidates": [{"content": {"parts": [{"text": json.dumps(FAKE, ensure_ascii=False)}]}}]})


def _png():
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (40, 30), "white").save(buf, "PNG")
    return buf.getvalue()


def _member(c, name):
    c.post("/api/admin/users", json={"username": name, "password": name + "-pass"})
    m = TestClient(c.app)
    m.post("/api/auth/login", json={"username": name, "password": name + "-pass"})
    return m


def test_ai_reads_photos_and_fills_pool(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(vision.urllib.request, "urlopen", _fake_urlopen)
    a, b = _member(client, "ayse"), _member(client, "bora")
    up = a.post("/api/upload-images", files=[("files", ("IMG_1.png", _png(), "image/png"))], data={"course": "Fizik"}).json()
    r = a.post(f"/api/topics/{up['topic_id']}/analyze")
    assert r.status_code == 200, r.text
    assert r.json()["title"] == "Ohm Kanunu" and r.json()["counts"]["problems"] == 1
    t = a.get(f"/api/topics/{up['topic_id']}").json()
    assert t["level"] == "intermediate" and t["pool_key"] == "ohm kanunu" and len(t["items"]) == 2
    assert t["slides"][0]["title"] == "Ohm kanunu"
    probs = a.get("/api/problems", params={"topic_id": up["topic_id"]}).json()
    assert probs[0]["answer_value"] == 3

    # bora uploads the same topic → sees ayşe's extracted content anonymously, never her photos/topic
    up2 = b.post("/api/upload-images", files=[("files", ("x.png", _png(), "image/png"))], data={"course": "Fizik"}).json()
    FAKE2 = dict(FAKE, items=[FAKE["items"][0]], problems=[])
    monkeypatch.setattr(vision.urllib.request, "urlopen", lambda req, timeout=0: _Resp(
        {"candidates": [{"content": {"parts": [{"text": json.dumps(FAKE2)}]}}]}))
    assert b.post(f"/api/topics/{up2['topic_id']}/analyze").status_code == 200
    t2 = b.get(f"/api/topics/{up2['topic_id']}").json()
    assert t2["pool"]["topics"] == 1 and t2["pool"]["problems"] == 1
    assert [i["title"] for i in t2["pool"]["items"]] == ["Direnç"]          # duplicate formula de-duplicated
    pp = [p for p in b.get("/api/problems", params={"topic_id": up2["topic_id"]}).json() if p.get("pool")]
    assert len(pp) == 1 and pp[0]["topic"] == "🌐 Ortak havuz"
    cards = b.get("/api/flashcards", params={"topic_id": up2["topic_id"]}).json()
    assert any(c.get("pool") for c in cards)
    assert b.get(f"/api/topics/{up['topic_id']}").status_code == 404     # her topic stays private
    assert b.get(up["pages"][0]["url"]).status_code == 404               # and her photo
    assert b.delete(f"/api/problems/{pp[0]['id']}").status_code == 404   # pool content isn't editable by others
    ex = b.post("/api/exams", json={"topic_ids": [up2["topic_id"]], "count": 5})
    assert ex.status_code == 200 and len(ex.json()["questions"]) == 1


def test_analyze_without_key(client, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    up = client.post("/api/upload-images", files=[("files", ("a.png", _png(), "image/png"))]).json()
    r = client.post(f"/api/topics/{up['topic_id']}/analyze")
    assert r.status_code == 503 and "anahtar" in r.json()["detail"]


def test_ocr_junk_filter():
    for junk in ["RE = WN :==)", "a.PwuFede : 9 =", "3DYMis(s1)|\\W = byt Jule]Ye3", "Ea > de,[= OI9", "i = |"]:
        assert ocr_junk(junk), junk
    for ok in ["V = I R", "F = m a", "Ohm kanunu V = I R", "x^2 + y^2 = r^2", "Kinetik enerji E = 1/2 m v^2"]:
        assert not ocr_junk(ok), ok
    assert pool_key("  Eğik Atış! ") == "egik atis"


def test_own_gemini_key(client, monkeypatch):
    from core import limits
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(limits, "AI_PER_DAY", 0)
    seen = []

    def fake(req, timeout=0):
        seen.append(req.get_header("X-goog-api-key"))
        if "models?" in req.full_url:
            return _Resp({"models": []})
        return _fake_urlopen(req)
    monkeypatch.setattr(vision.urllib.request, "urlopen", fake)
    a = _member(client, "ayse")
    assert a.get("/api/auth/gemini-key").json()["has_key"] is False
    assert a.post("/api/auth/gemini-key", json={"key": "kisa"}).status_code == 400
    key = "AIzaSyTEST_member_key_1234567890abcd"
    r = a.post("/api/auth/gemini-key", json={"key": key})
    assert r.status_code == 200 and r.json() == {"has_key": True, "hint": "••••abcd"}
    raw = client.app.state.db.one("SELECT gemini_key FROM users WHERE username='ayse'")["gemini_key"]
    assert key not in raw                                             # stored encrypted
    assert key not in a.get("/api/auth/gemini-key").text              # never sent back
    assert key not in a.get("/api/auth/status").text
    up = a.post("/api/upload-images", files=[("files", ("a.png", _png(), "image/png"))]).json()
    r = a.post(f"/api/topics/{up['topic_id']}/analyze")             # no shared key, AI limit 0 → own key works
    assert r.status_code == 200, r.text
    assert seen[-1] == key
    b = _member(client, "bora")
    up2 = b.post("/api/upload-images", files=[("files", ("a.png", _png(), "image/png"))]).json()
    assert b.post(f"/api/topics/{up2['topic_id']}/analyze").status_code == 503   # bora has no key, no shared key
    assert a.delete("/api/auth/gemini-key").json()["has_key"] is False


def test_ai_analyzes_documents(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    bodies = []

    def fake(req, timeout=0):
        if "models?" in req.full_url:
            return _Resp({"models": []})
        bodies.append(json.loads(req.data))
        doc = dict(FAKE, pages=[])
        return _Resp({"candidates": [{"content": {"parts": [{"text": json.dumps(doc)}]}}]})
    monkeypatch.setattr(vision.urllib.request, "urlopen", fake)
    md = ("# Elektrik\n\n## Ohm kanunu\nBir iletkenden gecen akim, uclari arasindaki gerilimle dogru orantilidir.\n"
          "Gerilim V = I R\n\n## Elektriksel guc\nBir devre elemaninin harcadigi guc P = V I ile bulunur.\n").encode()
    r = client.post("/api/upload", files={"file": ("ders.md", md, "text/markdown")}, data={"course": "Fizik"})
    tid = r.json()["topic_id"]
    before = client.get(f"/api/topics/{tid}").json()
    r = client.post(f"/api/topics/{tid}/analyze")
    assert r.status_code == 200, r.text
    assert "=== Sayfa 1 ===" in bodies[-1]["contents"][0]["parts"][1]["text"]
    t = client.get(f"/api/topics/{tid}").json()
    assert t["level"] == "intermediate" and t["pool_key"] == "ohm kanunu"
    assert [s["clean_text"] for s in t["slides"]] == [s["clean_text"] for s in before["slides"]]  # file text kept
    assert {i["title"] for i in t["items"]} == {"Ohm kanunu", "Direnç"}
    assert r.json()["counts"]["problems"] == 1


def test_scanned_pdf_keeps_page_images(client):
    import fitz
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (600, 800), "white").save(buf, "PNG")
    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(page.rect, stream=buf.getvalue())
    pdf = doc.tobytes()
    r = client.post("/api/upload", files={"file": ("tarama.pdf", pdf, "application/pdf")}, data={"course": "C"})
    assert r.status_code == 200, r.text
    t = client.get(f"/api/topics/{r.json()['topic_id']}").json()
    assert len(t["images"]) == 1 and client.get(t["images"][0]["url"]).status_code == 200


def _http429(body):
    import urllib.error
    return urllib.error.HTTPError("u", 429, "quota", {}, io.BytesIO(json.dumps(body).encode()))


def test_quota_messages_and_settings(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "shared-key")
    day = {"error": {"code": 429, "details": [{"@type": "type.googleapis.com/google.rpc.QuotaFailure",
                                                "violations": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}]}]}}
    minute = {"error": {"code": 429, "details": [
        {"@type": "type.googleapis.com/google.rpc.QuotaFailure",
         "violations": [{"quotaId": "GenerateRequestsPerMinutePerProjectPerModel-FreeTier"}]},
        {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "37s"}]}}
    state = {"body": day, "models": []}

    def fake(req, timeout=0):
        if "models?" in req.full_url:
            return _Resp({"models": [{"name": f"models/{m}", "supportedGenerationMethods": ["generateContent"]}
                                     for m in ("gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.5-pro")]})
        state["models"].append(req.full_url.split("/models/")[1].split(":")[0])
        raise _http429(state["body"])
    monkeypatch.setattr(vision.urllib.request, "urlopen", fake)
    a = _member(client, "ayse")
    up = a.post("/api/upload-images", files=[("files", ("a.png", _png(), "image/png"))]).json()
    r = a.post(f"/api/topics/{up['topic_id']}/analyze")
    assert r.status_code == 429 and "Ortak" in r.json()["detail"] and "günlük" in r.json()["detail"]
    assert "kendi ücretsiz anahtarını" in r.json()["detail"]
    assert "gemini-2.5-pro" not in state["models"]                      # pro only in Argon mode
    state["body"] = minute
    r = a.post(f"/api/topics/{up['topic_id']}/analyze")
    assert r.status_code == 429 and "37 saniye" in r.json()["detail"]

    # own key + settings
    monkeypatch.setattr(vision, "check_key", lambda k: True)
    a.post("/api/auth/gemini-key", json={"key": "AIzaSyOWN_key_for_tests_000000000000"})
    s = a.post("/api/auth/ai-settings", json={"mode": "argon", "questions": 99, "daily_cap": 1}).json()["settings"]
    assert s == {"mode": "argon", "questions": 8, "daily_cap": 1}
    state["body"], state["models"] = day, []
    r = a.post(f"/api/topics/{up['topic_id']}/analyze")
    assert "Kendi Gemini anahtarının" in r.json()["detail"] and state["models"][0] == "gemini-2.5-pro"
    # daily cap: one successful own-key read, then blocked
    monkeypatch.setattr(vision.urllib.request, "urlopen", lambda req, timeout=0: _Resp(
        {"models": []} if "models?" in req.full_url else
        {"candidates": [{"content": {"parts": [{"text": json.dumps(FAKE)}]}}]}))
    assert a.post(f"/api/topics/{up['topic_id']}/analyze").status_code == 200
    r = a.post(f"/api/topics/{up['topic_id']}/analyze")
    assert r.status_code == 429 and "Kendine koyduğun" in r.json()["detail"]
    d = a.get("/api/auth/ai-settings").json()
    assert d["own_key"] and d["used_today"] == 1 and set(d["modes"]) == {"hidrojen", "neon", "argon"}


def test_shared_key_protection(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "shared-key")
    monkeypatch.setattr(vision.urllib.request, "urlopen", lambda req, timeout=0: _Resp(
        {"models": []} if "models?" in req.full_url else
        {"candidates": [{"content": {"parts": [{"text": json.dumps(FAKE)}]}}]}))
    d = client.get("/api/admin/ai-limits").json()
    assert d["member_per_day"] == limits.AI_PER_DAY == 25 and d["site_per_day"] == 500 and d["members"] == 0
    assert client.post("/api/admin/ai-limits", json={"member_per_day": 2, "site_per_day": 3}).json()["site_per_day"] == 3
    a, b = _member(client, "ayse"), _member(client, "bora")
    assert a.get("/api/admin/ai-limits").status_code == 403
    ta = a.post("/api/upload-images", files=[("files", ("a.png", _png(), "image/png"))]).json()["topic_id"]
    tb = b.post("/api/upload-images", files=[("files", ("a.png", _png(), "image/png"))]).json()["topic_id"]
    assert a.post(f"/api/topics/{ta}/analyze").status_code == 200
    assert a.post(f"/api/topics/{ta}/analyze").status_code == 200
    r = a.post(f"/api/topics/{ta}/analyze")                              # ayşe: 2 per day
    assert r.status_code == 429 and "kendi ücretsiz anahtarını" in r.json()["detail"]
    assert b.post(f"/api/topics/{tb}/analyze").status_code == 200        # site total 3 reached
    r = b.post(f"/api/topics/{tb}/analyze")
    assert r.status_code == 429 and "üye payı" in r.json()["detail"]
    tc = client.post("/api/upload-images", files=[("files", ("a.png", _png(), "image/png"))]).json()["topic_id"]
    assert client.post(f"/api/topics/{tc}/analyze").status_code == 200  # admin is never blocked
    d = client.get("/api/admin/ai-limits").json()
    assert d["members"] == 3 and d["admins"] == 1
    u = a.get("/api/my-usage").json()
    assert u["ai_today"] == 2 and u["ai_per_day"] == 2 and u["own_key"] is False
