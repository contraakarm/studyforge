"""Read whiteboard / notebook photos with Google Gemini (free tier key in GEMINI_API_KEY).

Handwriting and formulas are far beyond Tesseract; Gemini reads the photo and returns structured study notes:
page titles, a clean transcription, formulas (LaTeX), definitions, laws, examples and flashcards.
"""
from __future__ import annotations

import base64
import json
import os
import re
import time
import urllib.error
import urllib.request

FALLBACK_MODELS = ["gemini-2.5-flash", "gemini-flash-latest", "gemini-2.5-flash-lite", "gemini-2.0-flash",
                   "gemini-flash-lite-latest"]
_models_cache: dict = {}
URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
BATCH = 6          # photos per request
KINDS = {"definition", "law", "equation", "example", "note"}


class VisionError(RuntimeError):
    """kind: invalid | quota_day | quota_min | busy | other; wait = seconds until Google says to retry."""

    def __init__(self, msg: str, kind: str = "other", wait: int = 0):
        super().__init__(msg)
        self.kind, self.wait = kind, wait


# reading modes a member with an own key can pick (shared key always uses "neon")
MODES = {
    "hidrojen": "Hidrojen · hızlı ve hafif (flash-lite), kotayı en az harcar",
    "neon": "Neon · dengeli (flash), önerilen",
    "argon": "Argon · en detaylı (pro), yavaş; ücretsiz kotası düşük",
}


def available() -> bool:
    return bool(os.environ.get("GEMINI_API_KEY", "").strip())


PROMPT = """Sen bir ders notu asistanısın. Ekteki {n} fotoğraf bir öğrencinin tahta / defter fotoğrafları
(ders: "{course}"). El yazısı, çizim ve formül içerebilir. Her fotoğrafı dikkatle oku ve SADECE aşağıdaki JSON'u döndür.

{{
  "topic": "<konunun kısa, anlamlı başlığı (ör. 'Ohm Kanunu ve Dirençler')>",
  "pool_key": "<konunun standart, genel adı, küçük harf (ör. 'ohm kanunu', 'eğik atış', 'limit ve süreklilik')>",
  "lesson_key": "<aşağıdaki DERS LİSTESİ'nden bu notlara uyan anahtar, birebir aynı yaz; hiçbiri uymuyorsa boş>",
  "level": "beginner|intermediate|advanced",
  "level_reason": "<tahtadaki örneklerin zorluğu hakkında tek cümle>",
  "summary": "<1-2 cümle: bu notlarda ne anlatılıyor>",
  "pages": [
    {{"photo": 1, "title": "<bu fotoğraftaki alt başlık>",
      "text": "<fotoğraftaki yazının temiz, düzgün dökümü; satır satır, formüller $...$ içinde LaTeX>"}}
  ],
  "items": [
    {{"photo": 1, "kind": "equation|definition|law|example|note",
      "title": "<kısa ad, ör. 'Ohm kanunu'>", "latex": "<KaTeX formülü, yoksa boş>",
      "body": "<kısa açıklama: semboller ne anlama geliyor, birimler, ne zaman kullanılır>"}}
  ],
  "flashcards": [
    {{"front": "<soru ya da kavram>", "back_latex": "<formül, yoksa boş>", "back_text": "<kısa cevap>"}}
  ],
  "problems": [
    {{"level": "beginner|intermediate|advanced", "title": "<kısa başlık>",
      "question": "<sınav tarzı YENİ soru; satır içi matematik $...$>",
      "given": ["<verilen 1>"], "answer": "<sonuç ve birimi>", "angle_mode": "Deg",
      "steps": [{{"text": "<bu adım ne yapıyor>", "latex": "<kullanılan formül>",
                  "casio_expr": "<sadece sayılarla düz aritmetik, ör. (12/4)*2 ; değişken yok>", "unit": "<birim>"}}]}}
  ]
}}

Kurallar:
- Notların dili neyse onu kullan (Türkçe ise Türkçe).
- Okuyamadığın ya da emin olmadığın şeyi UYDURMA; atla. Karalama, tarih, sayfa numarası gibi şeyleri alma.
- "equation" sadece gerçek bir formül/denklem için; "latex" alanı geçerli KaTeX olsun.
- Çözülmüş soru varsa "example" olarak, adımlarıyla birlikte "body" içine yaz.
- Her önemli formül ve tanım için bir flashcard yaz.
- "level": tahtadaki örnek/soruların zorluğu (örnek yoksa anlatılan konunun seviyesi).
- "problems": tahtadakilerle AYNI konuda {nq} YENİ, sayısal, adım adım çözümlü soru üret (tahtadaki soruları
  kopyalama). Seviyeler: beginner = tek formül, tek adım; intermediate = 2-3 adım ya da iki formülü birleştirme;
  advanced = çok adımlı, kavramları birleştiren sınav sorusu. Çoğunluğu tahtadaki seviyede olsun, en az bir
  beginner ve bir advanced da ekle; her sorunun "level" alanını doldur. Sayısal cevabı doğru hesapla; son adımın casio_expr'i cevabı versin.
- Fotoğraf boşsa ya da ders notu değilse o fotoğraf için pages'e boş "text" yaz, item ekleme.
- "lesson_key": notların anlattığı konu listedeki derslerden biriyse onun anahtarını yaz (tırnak içindeki metin);
  emin değilsen ya da konu listede yoksa boş bırak.

DERS LİSTESİ (anahtar · ders ve hafta · başlık):
{catalog}"""


def _available_models(key: str) -> list[str]:
    """Vision-capable flash/pro models this key can use (asks Google once per hour per key)."""
    import hashlib
    ck = hashlib.sha256(key.encode()).hexdigest()[:16]
    hit = _models_cache.get(ck)
    if hit and hit[0] > time.time() - 3600:
        return hit[1]
    found: list[str] = []
    try:
        req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200",
                                     headers={"x-goog-api-key": key})
        with urllib.request.urlopen(req, timeout=20) as r:
            for m in json.loads(r.read()).get("models", []):
                name = m.get("name", "").split("/")[-1]
                if ("generateContent" in m.get("supportedGenerationMethods", []) and re.search(r"flash|pro", name)
                        and name.startswith("gemini")
                        and not re.search(r"tts|image|audio|live|embed|thinking|exp|computer", name)):
                    found.append(name)
    except Exception:  # noqa: BLE001 - fall back to the known names
        found = []

    found = sorted(set(found)) or FALLBACK_MODELS + ["gemini-2.5-pro"]
    _models_cache[ck] = (time.time(), found)
    return found


def models(key: str, mode: str = "neon") -> list[str]:
    """Models to try for a reading mode, best first."""
    pref = [m for m in [os.environ.get("GEMINI_MODEL", "")] if m]

    def ver(n: str) -> float:
        v = re.search(r"(\d+(?:\.\d+)?)", n)
        return -(float(v.group(1)) if v else 0)

    def tier(n: str) -> int:
        kind = "pro" if "pro" in n else ("lite" if "lite" in n else "flash")
        order = {"hidrojen": ["lite", "flash", "pro"], "neon": ["flash", "lite", "pro"],
                 "argon": ["pro", "flash", "lite"]}.get(mode, ["flash", "lite", "pro"])
        return order.index(kind)
    ranked = sorted(_available_models(key), key=lambda n: (tier(n), ver(n), "preview" in n, n))
    if mode != "argon":
        ranked = [n for n in ranked if "pro" not in n] or ranked  # pro: only when asked for (tiny free quota)
    return pref + ranked[:6]


def _quota(body: str) -> tuple[str, int]:
    """429 body → ('quota_day'|'quota_min', seconds to wait)."""
    kind, wait = "quota_min", 60
    try:
        det = json.loads(body).get("error", {}).get("details", [])
    except ValueError:
        det = []
    for d in det:
        for v in d.get("violations", []) or []:
            if "PerDay" in str(v.get("quotaId", "")) or "per_day" in str(v.get("quotaMetric", "")).lower():
                kind = "quota_day"
        if str(d.get("@type", "")).endswith("RetryInfo"):
            m = re.match(r"(\d+)", str(d.get("retryDelay", "")))
            if m:
                wait = int(m.group(1))
    if "PerDay" in body:
        kind = "quota_day"
    return kind, wait


def _call(key: str, parts: list, timeout: int = 150, mode: str = "neon") -> dict:
    body = json.dumps({"contents": [{"role": "user", "parts": parts}],
                       "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2}}).encode()
    last, tried, quota = "", [], None
    for model in models(key, mode):
        tried.append(model)
        for attempt in range(2):
            req = urllib.request.Request(URL.format(model=model), data=body, method="POST",
                                         headers={"Content-Type": "application/json", "x-goog-api-key": key})
            try:
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    data = json.loads(r.read())
            except urllib.error.HTTPError as e:
                full = e.read().decode("utf-8", "replace")
                msg = full[:300]
                last = f"{e.code}: {msg}"
                if e.code in (400, 401, 403) and ("API key" in msg or "API_KEY" in msg or e.code != 400):
                    raise VisionError("Gemini anahtarı geçersiz ya da yetkisiz.", "invalid") from e
                if e.code == 429:
                    k, w = _quota(full)
                    # report the soonest way out: a per-minute limit on any model beats a per-day one
                    if quota is None or (quota[0] == "quota_day" and k == "quota_min"):
                        quota = (k, w)
                    elif k == quota[0] == "quota_min":
                        quota = (k, min(w, quota[1]))
                    break  # this model's quota is used up → next model (each has its own quota)
                if e.code == 429 or e.code >= 500:  # busy / quota → one short retry, then the next model
                    if attempt == 0:
                        time.sleep(3)
                    continue
                break  # e.g. 404 model not found → next model
            except (urllib.error.URLError, TimeoutError) as e:
                last = str(e)
                time.sleep(2)
                continue
            try:
                text = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
                return _parse(text)
            except (KeyError, IndexError, ValueError) as e:
                last = f"yanıt okunamadı: {e}"
                break
    if quota:
        if quota[0] == "quota_day":
            raise VisionError("Gemini'nin günlük ücretsiz limiti doldu.", "quota_day")
        raise VisionError("Gemini'nin dakikalık ücretsiz limiti doldu.", "quota_min", quota[1])
    if last.startswith("503") or last.startswith("500"):
        raise VisionError("Google'ın yapay zekâ sunucuları şu an çok yoğun. Birkaç dakika sonra "
                          "“Yapay zekâ ile yeniden oku” butonuna tekrar bas.", "busy")
    raise VisionError(f"Fotoğraflar yapay zekâ ile okunamadı ({', '.join(tried)}: {last[:160]})")


def _parse(text: str) -> dict:
    text = text.strip()
    m = re.search(r"\{.*\}", text, re.S)
    data = json.loads(m.group(0) if m else text)
    if not isinstance(data, dict):
        raise ValueError("JSON nesnesi değil")
    return data


def check_key(key: str) -> bool:
    """True if Google accepts the key (lists models with it)."""
    try:
        req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=1",
                                     headers={"x-goog-api-key": key})
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status == 200
    except urllib.error.HTTPError as e:
        if e.code in (400, 401, 403):
            return False
        raise VisionError("Anahtar şu an doğrulanamadı, biraz sonra tekrar dene.") from e
    except (urllib.error.URLError, TimeoutError) as e:
        raise VisionError("Anahtar şu an doğrulanamadı, biraz sonra tekrar dene.") from e


TEXT_PROMPT = """Sen bir ders notu asistanısın. Aşağıda bir öğrencinin yüklediği ders dokümanının (PDF / slayt / not)
{n} sayfasının metni var (ders: "{course}"). Metin PDF'ten otomatik çıkarıldığı için formüller bozuk görünebilir;
anlamını çözüp düzgün LaTeX'e çevir. Fotoğraf yerine SAYFA numarası kullan: "photo" alanı = sayfa numarası (1..{n}).
Dönüş biçimi ve kurallar aşağıdaki ile AYNI, sadece JSON döndür.

"""


def _merge(out: dict, res: dict, start: int, n: int) -> None:
    for k in ("topic", "pool_key", "lesson_key", "level", "level_reason"):
        out[k] = out[k] or str(res.get(k) or "").strip()
    if res.get("summary"):
        out["summary"] = (out["summary"] + " " + str(res["summary"]).strip()).strip()
    for p in res.get("pages") or []:
        if isinstance(p, dict):
            out["pages"].append(dict(p, photo=_photo(p, start, n)))
    for it in res.get("items") or []:
        if isinstance(it, dict) and it.get("kind") in KINDS and (it.get("title") or it.get("latex")):
            out["items"].append(dict(it, photo=_photo(it, start, n)))
    out["flashcards"] += [c for c in res.get("flashcards") or [] if isinstance(c, dict) and c.get("front")]
    out["problems"] += [p for p in res.get("problems") or [] if isinstance(p, dict) and p.get("question")]


def _empty() -> dict:
    return {"topic": "", "pool_key": "", "lesson_key": "", "level": "", "level_reason": "", "summary": "", "pages": [],
            "items": [], "flashcards": [], "problems": []}


def _key(key: str | None) -> str:
    key = (key or os.environ.get("GEMINI_API_KEY", "")).strip()
    if not key:
        raise VisionError("Yapay zekâ ile okuma için Gemini anahtarı ayarlanmamış.")
    return key


def _done(out: dict) -> dict:
    from .levels import norm
    out["level"] = norm(out["level"], "")
    lvl = out["level"] or "intermediate"
    for p in out["problems"]:
        p["level"] = norm(p.get("level"), lvl)
    return out


def analyze(images: list[bytes], course: str = "", key: str | None = None, mode: str = "neon",
            questions: int = 4) -> dict:
    """images: JPEG bytes in page order → {topic, summary, pages[{photo,title,text}], items[...], flashcards[...]}."""
    key = _key(key)
    out = _empty()
    for start in range(0, len(images), BATCH):
        chunk = images[start:start + BATCH]
        parts: list = [{"text": PROMPT.format(n=len(chunk), course=course or "?", nq=questions,
                                                catalog=_catalog(course))}]
        for i, img in enumerate(chunk, 1):
            parts.append({"text": f"Fotoğraf {i}:"})
            parts.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(img).decode()}})
        _merge(out, _call(key, parts, mode=mode), start, len(chunk))
    return _done(out)


TEXT_CHUNK = 40000   # characters per request
TEXT_MAX = 120000    # whole document (free quota): later pages are skipped


def analyze_text(pages: list[str], course: str = "", key: str | None = None, mode: str = "neon",
                 questions: int = 4) -> dict:
    """Text of a document's pages (in order) → same structure as analyze(); "photo" = page position."""
    key = _key(key)
    out = _empty()
    chunks: list[tuple[int, list[str]]] = []
    total, cur, cur_len, start = 0, [], 0, 0
    for i, text in enumerate(pages):
        text = (text or "").strip()[:TEXT_CHUNK]
        if total + len(text) > TEXT_MAX:
            break
        if cur and cur_len + len(text) > TEXT_CHUNK:
            chunks.append((start, cur))
            start, cur, cur_len = i, [], 0
        cur.append(text)
        cur_len += len(text)
        total += len(text)
    if cur:
        chunks.append((start, cur))
    for start, chunk in chunks:
        body = "\n\n".join(f"=== Sayfa {k} ===\n{t}" for k, t in enumerate(chunk, 1))
        prompt = (TEXT_PROMPT.format(n=len(chunk), course=course or "?")
                  + PROMPT.format(n=len(chunk), course=course or "?", nq=questions, catalog=_catalog(course)))
        _merge(out, _call(key, [{"text": prompt}, {"text": body}], mode=mode), start, len(chunk))
    out["pages_read"] = sum(len(c) for _, c in chunks)
    return _done(out)


def _catalog(course: str) -> str:
    from .topic_match import prompt_list
    return prompt_list(course)


def _photo(d: dict, start: int, n: int) -> int:
    try:
        k = int(d.get("photo") or 1)
    except (TypeError, ValueError):
        k = 1
    return start + min(max(k, 1), n)


LESSON_PROMPT = """Sen deneyimli bir üniversite/lise öğretmenisin. Öğrenci şu konuyu çalışmak istiyor: "{topic}"{course}.
{context}
Bu konu için Türkçe, sade ve sınav odaklı bir KONU ANLATIMI hazırla. SADECE aşağıdaki JSON'u döndür:

{{
  "title": "<konunun düzgün adı, ör. 'İş, Güç ve Enerji'>",
  "course": "<dersin adı, ör. 'Fizik'>",
  "intro": "<2-3 cümle: konu nedir, neden önemli>",
  "sections": [{{"title": "<alt başlık>", "text": "<açıklama; kısa paragraflar, satır içi formüller $...$>"}}],
  "formulas": [{{"name": "<formül adı>", "latex": "<KaTeX>", "meaning": "<semboller ve birimler>"}}],
  "examples": [{{"title": "<örnek başlığı>", "question": "<soru, $...$>",
                "steps": [{{"text": "<adım>", "latex": "<formül/işlem>"}}], "answer": "<cevap ve birim>"}}],
  "mistakes": ["<öğrencilerin sık yaptığı hata ve doğrusu>"],
  "problems": [
    {{"level": "beginner|intermediate|advanced", "title": "<kısa başlık>", "question": "<YENİ soru, $...$>", "given": ["<verilen>"],
      "answer": "<sonuç ve birim>", "angle_mode": "Deg",
      "steps": [{{"text": "<öğrenciye bu adımda ne yapacağını söyle>", "latex": "<kullanılacak formül>",
                 "casio_expr": "<sadece sayılarla düz aritmetik, ör. (12/4)*2>", "unit": "<birim>",
                 "hint": "<takılırsa kısa ipucu, cevabı söylemeden>"}}]}}
  ]
}}

Kurallar: 4-6 bölüm, temel formüllerin hepsi, 2 çözümlü örnek, 3-5 sık hata. "problems": 2 beginner (tek formül), 2 intermediate (2-3 adım), 2 advanced (çok adımlı, kavramları birleştiren);
her adımın casio_expr'i o adımın ara sonucunu versin, son adım cevabı versin; sayıları doğru hesapla."""


def lesson(topic: str, course: str = "", context: str = "", key: str | None = None, mode: str = "neon") -> dict:
    key = _key(key)
    prompt = LESSON_PROMPT.format(topic=topic, course=f' (ders: "{course}")' if course else "",
                                  context=("Ortak havuzda bu konu için zaten şunlar var, tutarlı ol:\n" + context) if context else "")
    data = _call(key, [{"text": prompt}], timeout=180, mode=mode)
    if not data.get("sections") and not data.get("problems"):
        raise VisionError("Yapay zekâ bu konu için anlatım üretemedi, konu adını biraz daha açık yazmayı dene.")
    return data


MORE_PROMPT = """You write exam questions for the university course "{course}", topic "{topic}".
A student has solved every {level} question we have on this topic and asked for one more.
Write ONE new {level} numerical question on the same topic. Levels:
- beginner: one formula, one calculation step;
- intermediate: 2-3 steps, or two ideas combined;
- advanced: a multi-step exam question that links several concepts.

Existing questions at this level (do NOT repeat them or just change their numbers; use a new situation):
{examples}

Write in the same language as the existing questions. Return ONLY this JSON:
{{"level": "{level}", "title": "<short title>", "question": "<the question; inline math as $...$>",
  "given": ["<given value>"], "answer": "<final answer with unit>", "angle_mode": "Deg",
  "steps": [{{"text": "<what this step does>", "latex": "<formula used, KaTeX>",
             "casio_expr": "<plain arithmetic with numbers only, e.g. (12/4)*2>", "unit": "<unit>",
             "hint": "<short hint that does not give the answer>"}}]}}

Rules: compute every number correctly; each step's casio_expr gives that step's result and the last step gives the
final answer; use only numbers, + - * / ^ ( ), sqrt, sin, cos, tan, asin, acos, atan, ln, log, exp, pi
(write 6.022*10^23, not 6.022e23); angles in degrees unless angle_mode is "Rad"."""


def more_problem(topic: str, course: str, level: str, examples: list[dict], key: str | None = None,
                 mode: str = "neon") -> dict:
    """One brand-new question at ``level`` for a topic whose questions at that level are used up."""
    key = _key(key)
    ex = "\n".join(f"- {e.get('title', '')}: {str(e.get('question', ''))[:300]}" for e in examples[:6]) or "- (none yet)"
    data = _call(key, [{"text": MORE_PROMPT.format(course=course or "?", topic=topic, level=level, examples=ex)}],
                 timeout=120, mode=mode)
    if isinstance(data.get("problems"), list) and data["problems"]:
        data = data["problems"][0]
    if not data.get("question") or not data.get("steps"):
        raise VisionError("Yapay zekâ bu konu için yeni bir soru yazamadı, biraz sonra tekrar dene.")
    data["level"] = level
    return data
