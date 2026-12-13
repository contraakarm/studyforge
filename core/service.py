"""Business logic shared by the API, the seed routine and tests."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .casio import enrich_steps
from .levels import guess as level_guess, norm as level_norm
from .db import Database

KIND_ORDER = ["heading", "definition", "law", "equation", "example", "note"]


# ---------------------------------------------------------------- private spaces
# topics.owner_id NULL = shared (admin content, everyone sees it); otherwise only that member sees it.
def vis(alias: str = "t", uid: int | None = None) -> str:
    """SQL condition: topic visible to user ``uid`` (None = shared content only)."""
    return f"({alias}.owner_id IS NULL OR {alias}.owner_id = {int(uid)})" if uid else f"{alias}.owner_id IS NULL"


def owner_for(user: dict | None) -> int | None:
    """Owner id for new content: admins publish to everyone, members write into their own space."""
    return None if not user or user.get("role") == "admin" else user["id"]


def can_see(db: Database, topic_id: int, uid: int | None) -> bool:
    return bool(db.one(f"SELECT id FROM topics t WHERE t.id=? AND {vis('t', uid)}", (topic_id,)))


def can_edit(db: Database, topic_id: int, user: dict | None) -> bool:
    t = db.one("SELECT owner_id FROM topics WHERE id=?", (topic_id,))
    return bool(t) and t["owner_id"] == owner_for(user)


# ---------------------------------------------------------------- ingest
def ingest_document(db: Database, path: str | Path, course: str, title: str | None = None,
                    owner_id: int | None = None) -> dict:
    from parser import parse_document  # local import keeps startup fast

    doc = parse_document(path, title)
    course_id = db.get_or_create_course(course)
    summary_bits = [it.title for p in doc.pages for it in p.items if it.kind == "heading"][:8]
    topic_id = db.create_topic(course_id, doc.title, Path(path).name,
                               "Slides: " + ", ".join(summary_bits) if summary_bits else "",
                               doc.markdown, origin="upload", owner_id=owner_id)
    for pg in doc.pages:
        sid = db.add_slide(topic_id, pg.page_no, pg.title, pg.clean_text)
        for it in pg.items:
            if it.kind == "heading":
                continue
            db.add_item(topic_id, it.kind, it.title, it.body, it.latex, sid)
    for c in doc.flashcards:
        db.add_flashcard(topic_id, c["front"], c["back_latex"], c["back_text"], "parsed")
    return {"topic_id": topic_id, "title": doc.title, "counts": doc.counts}


def ingest_images(db: Database, files: list[tuple[str, bytes]], course: str, title: str | None = None,
                  owner_id: int | None = None, prepared: list | None = None) -> dict:
    """Photos → one topic; every photo becomes a page. Text comes later from OCR (see apply_ocr)."""
    from datetime import datetime
    from .images import normalize

    if not files:
        raise ValueError("Resim yok")
    if prepared is None:
        prepared = [(name, normalize(raw)) for name, raw in files]  # validate all before writing anything
    prepared = [(name, *norm) for name, norm in prepared]
    if not title:
        title = (Path(files[0][0]).stem.replace("_", " ") if len(files) == 1
                 else f"Tahta fotoğrafları {datetime.now():%d.%m.%Y %H:%M}")
    course_id = db.get_or_create_course(course)
    names = ", ".join(n for n, _ in files)
    topic_id = db.create_topic(course_id, title, names[:120] + ("…" if len(names) > 120 else ""), "", "",
                               origin="upload", owner_id=owner_id)
    pages = []
    for i, (name, data, w, h) in enumerate(prepared, 1):
        sid = db.add_slide(topic_id, i, f"Fotoğraf {i}", "")
        with db.tx() as c:
            iid = c.execute("INSERT INTO images(topic_id, slide_id, filename, mime, width, height, data) "
                            "VALUES (?,?,?,?,?,?,?)", (topic_id, sid, name, "image/jpeg", w, h, data)).lastrowid
        pages.append({"slide_id": sid, "image_id": iid, "url": f"/api/images/{iid}", "width": w, "height": h})
    return {"topic_id": topic_id, "title": title, "pages": pages,
            "counts": {"pages": len(pages), "flashcards": 0}}


_JUNK_CHARS = set("|]\\[{}~@#&;§¢©®°")


def ocr_junk(text: str) -> bool:
    """Heuristic for Tesseract output that is noise, not a real formula / sentence (handwriting misreads)."""
    t = (text or "").strip()
    if len(t) < 3 or any(ch in _JUNK_CHARS for ch in t):
        return True
    if re.search(r"==|:=|=\)|\(=|[=:]\s*$|^\s*[=:]", t):
        return True
    toks = re.findall(r"[A-Za-zÇĞİÖŞÜçğıöşü]+", t)
    if any(len(w) >= 3 and re.search(r"[a-zçğıöşü][A-ZÇĞİÖŞÜ]", w) for w in toks):  # "PwuFede", "YDMis"
        return True
    longish = [w for w in toks if len(w) >= 4]
    if longish and sum(1 for w in longish if not re.search(r"[aeıioöuüAEIİOÖUÜ]", w)) / len(longish) > 0.4:
        return True
    return False


def apply_ocr(db: Database, topic_id: int, texts: dict[int, str], conf: dict[int, float] | None = None) -> dict:
    """Store OCR text for photo pages and run the same formula/definition extraction as for PDFs."""
    from parser.extractor import Page, extract_items, make_flashcards

    slides = {s["id"]: s for s in db.q("SELECT id, page_no, title FROM slides WHERE topic_id=?", (topic_id,))}
    pages = []
    for sid, text in texts.items():
        sid = int(sid)
        if sid not in slides:
            continue
        lines = [ln.strip() for ln in (text or "").splitlines() if len(ln.strip()) > 1]
        with db.tx() as c:
            c.execute("UPDATE slides SET clean_text=? WHERE id=?", ("\n".join(lines), sid))
            c.execute("DELETE FROM items WHERE slide_id=?", (sid,))
        pages.append((sid, Page(slides[sid]["page_no"], slides[sid]["title"], lines)))
    parsed = extract_items([p for _, p in pages])
    counts: dict[str, int] = {}
    conf = conf or {}
    for (sid, _), pg in zip(pages, parsed):
        if conf.get(sid, 100) < 55:  # the reader itself wasn't sure → keep the text, make no cards
            pg.items = []
            continue
        pg.items = [it for it in pg.items if it.kind == "heading"
                    or not ocr_junk(f"{it.title} {it.latex or it.body}")]
        for it in pg.items:
            if it.kind == "heading":
                continue
            db.add_item(topic_id, it.kind, it.title, it.body, it.latex, sid)
            counts[it.kind] = counts.get(it.kind, 0) + 1
    with db.tx() as c:
        c.execute("DELETE FROM flashcards WHERE topic_id=? AND origin='ocr'", (topic_id,))
    cards = [c for c in make_flashcards(parsed) if not ocr_junk(f"{c['front']} {c['back_latex'] or c['back_text']}")]
    for card in cards:
        db.add_flashcard(topic_id, card["front"], card["back_latex"], card["back_text"], "ocr")
    all_slides = db.q("SELECT title, clean_text FROM slides WHERE topic_id=? ORDER BY page_no", (topic_id,))
    md = "\n\n".join(f"## {s['title']}\n{s['clean_text']}" for s in all_slides)
    words = sum(len((t or "").split()) for t in texts.values())
    with db.tx() as c:
        c.execute("UPDATE topics SET markdown=?, summary=? WHERE id=?",
                  (md, f"{len(all_slides)} fotoğraf · yazı tanıma ile {words} kelime okundu", topic_id))
    counts["pages"] = len(pages)
    counts["flashcards"] = len(cards)
    counts["words"] = words
    ocr_text = "\n".join(texts.values())
    lesson = link_lesson(db, topic_id, ocr_text, [i["latex"] for i in db.q(
        "SELECT latex FROM items WHERE topic_id=? AND latex<>''", (topic_id,))])
    if lesson:
        with db.tx() as c:
            c.execute("UPDATE topics SET pool_key=? WHERE id=?", (lesson["key"], topic_id))
    return {"topic_id": topic_id, "counts": counts, "lesson": lesson}


def _course_of(db: Database, topic_id: int) -> str:
    r = db.one("SELECT c.name FROM topics t JOIN courses c ON c.id=t.course_id WHERE t.id=?", (topic_id,))
    return r["name"] if r else ""


def lesson_for_key(db: Database, key: str | None) -> dict | None:
    """The course lesson filed under this pool key, with its week (None if there is none)."""
    if not key:
        return None
    from .topic_match import info
    row = db.one("SELECT id, title FROM lessons WHERE pool_key=?", (key,))
    if not row:
        return None
    meta = info(key) or {}
    return {"id": row["id"], "key": key, "title": row["title"], "week": meta.get("week"), "course": meta.get("course")}


def link_lesson(db: Database, topic_id: int, text: str, latex: list[str], ai_key: str = "") -> dict | None:
    """Which hand-written lesson these notes belong to: the AI's pick if it is a real lesson key, else the free local
    matcher. Returns lesson_for_key(...) or None."""
    from .topic_match import keys, match
    key = pool_key(ai_key)
    if key not in keys():
        m = match(text, _course_of(db, topic_id), latex)
        key = m["key"] if m else ""
    return lesson_for_key(db, key)


# ---------------------------------------------------------------- shared pool
# Everything read from photos is filed under a normalised topic name (pool_key). Photos and topic pages stay
# private, but the extracted formulas / definitions / questions of every shared topic with the same key are
# offered to everyone studying that topic — anonymously (no owner, no file names).
_FOLD = str.maketrans("çğıöşüâîûÇĞİÖŞÜÂÎÛ", "cgiosuaiuCGIOSUAIU")


def pool_key(name: str) -> str:
    s = (name or "").translate(_FOLD).lower()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()[:80]


def pool_topic_ids(db: Database, topic_id: int) -> list[int]:
    """Other shared topics in the same pool as ``topic_id``."""
    t = db.one("SELECT pool_key FROM topics WHERE id=?", (topic_id,))
    if not t or not t["pool_key"]:
        return []
    return [r["id"] for r in db.q("SELECT id FROM topics WHERE pool_key=? AND id<>? AND COALESCE(share,1)=1",
                                  (t["pool_key"], topic_id))]


def more_from_pool(db: Database, topic_id: int, level: str, exclude: list[int]) -> dict | None:
    """A question at ``level`` from this topic or its shared pool that the student hasn't had yet (no AI used)."""
    import random
    ids = [topic_id] + pool_topic_ids(db, topic_id)
    skip = {int(x) for x in exclude if str(x).isdigit()}
    rows = db.q(f"SELECT p.*, t.title topic FROM problems p JOIN topics t ON t.id=p.topic_id "
                f"WHERE p.topic_id IN ({','.join('?' * len(ids))}) ORDER BY p.id", ids)
    fits = [r for r in (problem_row(x) for x in rows if x["id"] not in skip)
            if r["level"] == level and r["answer_value"] is not None]
    if not fits:
        return None
    pick = random.choice(fits)
    if pick["topic_id"] != topic_id:   # someone else's topic: show it anonymously, like the rest of the pool
        pick.update(topic="🌐 Ortak havuz", pool=True)
    return pick


def pool_for(db: Database, topic_id: int, uid: int | None) -> dict:
    """Pool content for a topic page: items and problems from other shared topics, de-duplicated, anonymous."""
    ids = pool_topic_ids(db, topic_id)
    if not ids:
        return {"topics": 0, "items": [], "problems": 0}
    marks = ",".join("?" * len(ids))
    own = {(r["kind"], (r["latex"] or r["title"] or "").strip().lower())
           for r in db.q("SELECT kind, title, latex FROM items WHERE topic_id=?", (topic_id,))}
    items, seen = [], set(own)
    for r in db.q(f"SELECT kind, title, body, latex FROM items WHERE topic_id IN ({marks}) AND kind<>'heading' "
                  "ORDER BY id", ids):
        k = (r["kind"], (r["latex"] or r["title"] or "").strip().lower())
        if k in seen:
            continue
        seen.add(k)
        items.append(dict(r, pool=True))
    n_probs = db.one(f"SELECT COUNT(*) n FROM problems WHERE topic_id IN ({marks})", ids)["n"]
    return {"topics": len(ids), "items": items[:80], "problems": n_probs}


def _auto_title(db: Database, topic_id: int) -> bool:
    """True when the photo topic still has the name we gave it (date or file name), so AI may rename it."""
    t = db.one("SELECT title, source_file FROM topics WHERE id=?", (topic_id,))
    if not t:
        return False
    stems = {Path(n.strip()).stem.replace("_", " ") for n in (t["source_file"] or "").split(",")}
    return t["title"].startswith("Tahta fotoğrafları") or t["title"] in stems


def apply_vision(db: Database, topic_id: int, res: dict, keep_text: bool = False) -> dict:
    """Store what the AI read: page titles + text (photos only), formulas/definitions, cards, level-matched questions.
    ``keep_text`` (documents): the page text came from the file itself, keep it."""
    slides = db.q("SELECT id, page_no FROM slides WHERE topic_id=? ORDER BY page_no", (topic_id,))
    by_no = {i: s["id"] for i, s in enumerate(slides, 1)}  # "photo"/page position → slide
    with db.tx() as c:
        c.execute("DELETE FROM items WHERE topic_id=?", (topic_id,))
        c.execute("DELETE FROM flashcards WHERE topic_id=? AND origin IN ('ocr','ai-photo','parsed')", (topic_id,))
        c.execute("DELETE FROM problems WHERE topic_id=? AND origin='ai-photo'", (topic_id,))
    words = 0
    for p in ([] if keep_text else res.get("pages") or []):
        sid = by_no.get(p.get("photo"))
        if not sid:
            continue
        text = str(p.get("text") or "").strip()
        words += len(text.split())
        title = str(p.get("title") or "").strip()[:120] or f"Fotoğraf {p.get('photo')}"
        with db.tx() as c:
            c.execute("UPDATE slides SET title=?, clean_text=? WHERE id=?", (title, text, sid))
    counts: dict[str, int] = {}
    for it in res.get("items") or []:
        kind = it.get("kind")
        db.add_item(topic_id, kind, str(it.get("title") or "")[:200], str(it.get("body") or ""),
                    str(it.get("latex") or ""), by_no.get(it.get("photo")))
        counts[kind] = counts.get(kind, 0) + 1
    n_cards = 0
    for card in res.get("flashcards") or []:
        db.add_flashcard(topic_id, str(card.get("front"))[:500], str(card.get("back_latex") or ""),
                         str(card.get("back_text") or ""), "ai-photo")
        n_cards += 1
    n_probs = n_bad = 0
    for i, p in enumerate(res.get("problems") or [], 1):
        p = dict(p)
        p.setdefault("title", f"Soru {i}")
        given = p.get("given") or []
        p["given"] = [given] if isinstance(given, str) else [str(g) for g in given]
        steps = p.get("steps") or []
        steps = [st if isinstance(st, dict) else {"text": str(st)} for st in (steps if isinstance(steps, list) else [steps])]
        p["steps"] = enrich_steps(steps, p.get("angle_mode", "Deg"))
        if not answer_ok(p.get("answer", ""), final_value(p["steps"], p.get("angle_mode") or "Deg")[0]):
            n_bad += 1   # the AI's written answer disagrees with its own calculation: don't teach a wrong answer
            continue
        db.add_problem(topic_id, p, "ai-photo")
        n_probs += 1
    all_slides = db.q("SELECT title, clean_text FROM slides WHERE topic_id=? ORDER BY page_no", (topic_id,))
    md = "\n\n".join(f"## {s['title']}\n{s['clean_text']}" for s in all_slides)
    summary = str(res.get("summary") or "").strip() or f"{len(all_slides)} sayfa · yapay zekâ ile okundu"
    if keep_text and res.get("pages_read") and res["pages_read"] < len(all_slides):
        summary += f" · (ilk {res['pages_read']} / {len(all_slides)} sayfa analiz edildi)"
    if res.get("level_reason"):
        summary += " · Zorluk: " + str(res["level_reason"]).strip()
    items = res.get("items") or []
    lesson = link_lesson(db, topic_id, "\n".join([str(res.get("topic") or ""), str(res.get("summary") or ""), md]
                                                  + [f"{it.get('title', '')} {it.get('body', '')}" for it in items]),
                         [str(it.get("latex") or "") for it in items], str(res.get("lesson_key") or ""))
    pk = lesson["key"] if lesson else pool_key(str(res.get("pool_key") or res.get("topic") or ""))
    sets, args = (["summary=?"] if keep_text else ["markdown=?", "summary=?"]) + ["pool_key=?", "level=?"], (
        [summary[:800]] if keep_text else [md, summary[:800]]) + [pk or None, res.get("level") or None]
    topic = str(res.get("topic") or "").strip()
    if topic and _auto_title(db, topic_id):
        sets.append("title=?")
        args.append(topic[:120])
    with db.tx() as c:
        c.execute(f"UPDATE topics SET {', '.join(sets)} WHERE id=?", (*args, topic_id))
    counts.update(pages=len(all_slides), flashcards=n_cards, words=words, problems=n_probs, rejected=n_bad)
    return {"topic_id": topic_id, "counts": counts, "lesson": lesson,
            "title": db.one("SELECT title FROM topics WHERE id=?", (topic_id,))["title"]}


def seed_samples(db: Database, force: bool = False) -> list[int]:
    from sample_data.content import DEFAULT_COURSES, SAMPLES

    for name, icon in DEFAULT_COURSES:
        db.get_or_create_course(name, icon)
    if force:
        with db.tx() as c:
            c.execute("DELETE FROM topics WHERE origin='sample'")
    ids = []
    for s in SAMPLES:
        if db.one("SELECT id FROM topics WHERE origin='sample' AND title=?", (s["title"],)):
            continue  # already seeded (new samples added in later versions still get seeded)
        cid = db.get_or_create_course(s["course"], s.get("icon", "📘"))
        md = "\n\n".join(f"## {sl['title']}\n" + "\n".join(f"- {l}" for l in sl["lines"]) for sl in s["slides"])
        tid = db.create_topic(cid, s["title"], "sample (embedded)", s["summary"], md, origin="sample")
        slide_ids = []
        for i, sl in enumerate(s["slides"], 1):
            slide_ids.append(db.add_slide(tid, i, sl["title"], sl["title"] + "\n" + "\n".join(sl["lines"])))
        for kind, t, body, latex in s["items"]:
            db.add_item(tid, kind, t, body, latex)
        for front, bl, bt in s["flashcards"]:
            db.add_flashcard(tid, front, bl, bt, "sample")
        for p in s["problems"]:
            p = dict(p)
            p["steps"] = enrich_steps(p["steps"], p.get("angle_mode", "Deg"))
            db.add_problem(tid, p, "sample")
        ids.append(tid)
    return ids


# ---------------------------------------------------------------- read models
def problem_row(r: dict) -> dict:
    r = dict(r)
    r["given"] = json.loads(r.pop("given_json") or "[]")
    r["steps"] = json.loads(r.pop("steps_json") or "[]")
    r["answer_value"], r["answer_unit"], r["answer_prompt"] = final_value(r["steps"], r.get("angle_mode") or "Deg")
    r["level"] = r.get("level") or level_guess(r["steps"])   # no stored level (old imports): judge by length
    return r


_SUP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")


def answer_numbers(text: str) -> list[float]:
    """Every number written in an answer: '3.98 × 10⁻¹⁹ J', '2/3 ≈ 0.667', '30,000 m²', '−110.5 kJ'."""
    a = str(text or "").replace(",", "").replace("−", "-").translate(_SUP)
    out = [float(m.group(1)) * 10 ** int(m.group(2))
           for m in re.finditer(r"(-?\d+(?:\.\d+)?)\s*[×x*]\s*10\s*\^?\s*\{?\(?(-?\d+)", a)]
    out += [float(m.group(1)) / float(m.group(2))
            for m in re.finditer(r"(-?\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)", a) if float(m.group(2))]
    out += [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?(?:[eE]-?\d+)?", a)]
    return out


def answer_ok(answer: str, value: float | None) -> bool:
    """Does the written answer agree with what the steps compute? Lenient on purpose: rounding (5 %), sign,
    and unit prefixes or percent (×10^±2,3,6,9) are fine; an answer with no number can't be checked → True."""
    if value is None:
        return True
    nums = answer_numbers(answer)
    if not nums:
        return True
    v = abs(value)
    for w in (abs(n) for n in nums):
        for k in (0, 2, -2, 3, -3, 6, -6, 9, -9):
            if abs(v * 10 ** k - w) <= max(w * 0.05, 1e-12):
                return True
    return False


def final_value(steps: list[dict], angle: str = "Deg") -> tuple[float | None, str, str]:
    """The number an exam asks for = the last step that has a calculator expression."""
    from .casio import CasioError, convert
    for s in reversed(steps or []):
        if s.get("value") is not None:
            return s["value"], s.get("unit", ""), s.get("text", "")
        if s.get("casio_expr"):
            try:
                v = convert(s["casio_expr"], angle)["value"]
                if v == v:
                    return v, s.get("unit", ""), s.get("text", "")
            except CasioError:
                pass
    return None, "", ""


def subtopics(db: Database, topic_id: int) -> list[dict]:
    """Group a topic's items under its slides (= subtopics). Items without a slide are matched by text."""
    slides = db.q("SELECT id, page_no, title, clean_text FROM slides WHERE topic_id=? ORDER BY page_no", (topic_id,))
    items = db.q("SELECT * FROM items WHERE topic_id=? AND kind != 'heading' ORDER BY id", (topic_id,))
    groups = {s["id"]: {"slide_id": s["id"], "page_no": s["page_no"], "title": s["title"] or f"Slide {s['page_no']}",
                        "items": []} for s in slides}
    general = {"slide_id": None, "page_no": 999, "title": "General", "items": []}
    for it in items:
        sid = it.get("slide_id")
        if sid not in groups:
            sid = _best_slide(it, slides)
        (groups[sid] if sid in groups else general)["items"].append(it)
    out = [g for g in groups.values() if g["items"]]
    if general["items"]:
        out.append(general)
    return out


def _best_slide(item: dict, slides: list[dict]) -> int | None:
    words = {w for w in re.findall(r"[a-z]{4,}", f"{item.get('title', '')} {item.get('body', '')}".lower())}
    best, score = None, 0
    for s in slides:
        text = (s["clean_text"] or "").lower()
        sc = sum(1 for w in words if w in text) + (3 if (item.get("title") or "").lower() in text else 0)
        if sc > score:
            best, score = s["id"], sc
    return best if score >= 2 else None


# ---------------------------------------------------------------- generated practice & exams
def save_generated(db: Database, problems: list[dict], topic_id: int | None = None,
                   owner_id: int | None = None) -> list[int]:
    from .generators import COURSE_ICON
    ids = []
    for p in problems:
        tid = topic_id
        if not tid:
            course = p.get("course", "Practice")
            cid = db.get_or_create_course(course, COURSE_ICON.get(course, "📘"))
            title = f"Practice Generator – {course}"
            own = "owner_id IS NULL" if owner_id is None else f"owner_id = {int(owner_id)}"
            row = db.one(f"SELECT id FROM topics WHERE course_id=? AND title=? AND {own}", (cid, title))
            tid = row["id"] if row else db.create_topic(
                cid, title, "offline generator", "Randomised step-by-step problems generated offline.", "",
                origin="generated", owner_id=owner_id)
        ids.append(db.add_problem(tid, p, "generated"))
    return ids


def grade_answer(user: str | float | None, correct: float | None, rel_tol: float = 0.02) -> bool:
    if correct is None or user is None or user == "":
        return False
    try:
        u = float(str(user).replace(",", ".").replace("×10^", "e").replace("x10^", "e").replace(" ", ""))
    except ValueError:
        return False
    if correct == 0:
        return abs(u) < 1e-6
    return abs(u - correct) <= abs(correct) * rel_tol


def topic_detail(db: Database, topic_id: int, uid: int | None = None, check: bool = True) -> dict | None:
    t = db.one("SELECT t.*, c.name AS course, c.icon FROM topics t JOIN courses c ON c.id=t.course_id WHERE t.id=?"
               + (f" AND {vis('t', uid)}" if check else ""), (topic_id,))
    if not t:
        return None
    t["mine"] = t["owner_id"] is not None
    t.pop("markdown", None)
    t["slides"] = db.q("SELECT id, page_no, title, clean_text FROM slides WHERE topic_id=? ORDER BY page_no", (topic_id,))
    t["images"] = [dict(r, url=f"/api/images/{r['id']}") for r in db.q(
        "SELECT id, slide_id, filename, width, height FROM images WHERE topic_id=? ORDER BY id", (topic_id,))]
    items = db.q("SELECT * FROM items WHERE topic_id=? ORDER BY id", (topic_id,))
    items.sort(key=lambda i: KIND_ORDER.index(i["kind"]) if i["kind"] in KIND_ORDER else 99)
    t["items"] = items
    t["flashcard_count"] = db.one("SELECT COUNT(*) n FROM flashcards WHERE topic_id=?", (topic_id,))["n"]
    t["problem_count"] = db.one("SELECT COUNT(*) n FROM problems WHERE topic_id=?", (topic_id,))["n"]
    t["pool"] = pool_for(db, topic_id, uid)
    t["lesson"] = lesson_for_key(db, t.get("pool_key"))
    return t


def library(db: Database, uid: int | None = None, show_empty: bool = True) -> list[dict]:
    courses = db.q("SELECT c.*, (SELECT COUNT(*) FROM topics a WHERE a.course_id=c.id) AS n_all FROM courses c "
                   "ORDER BY c.id")
    topics = db.q("""SELECT t.id, t.course_id, t.title, t.summary, t.origin, t.source_file, t.created_at,
                     (SELECT COUNT(*) FROM flashcards f WHERE f.topic_id=t.id) AS cards,
                     (SELECT COUNT(*) FROM problems p WHERE p.topic_id=t.id) AS problems,
                     (SELECT COUNT(*) FROM items i WHERE i.topic_id=t.id AND i.kind='equation') AS formulas,
                     t.owner_id
                     FROM topics t WHERE """ + vis("t", uid) + " ORDER BY t.id")
    out = []
    for c in courses:
        c["topics"] = [dict(t, mine=t["owner_id"] is not None) for t in topics if t["course_id"] == c["id"]]
        n_all = c.pop("n_all")
        # hide courses that only hold other members' private topics (empty courses: admin only)
        if c["topics"] or (show_empty and n_all == 0):
            out.append(c)
    return out


def search(db: Database, q: str, limit: int = 60, uid: int | None = None) -> list[dict]:
    q = q.strip()
    if not q:
        return []
    like = f"%{q}%"
    out = []
    for r in db.q("""SELECT t.id topic_id, t.title topic, c.name course FROM topics t JOIN courses c ON c.id=t.course_id
                     WHERE (t.title LIKE ? OR t.summary LIKE ?) AND """ + vis("t", uid) + " LIMIT ?", (like, like, limit)):
        out.append({"type": "topic", "title": r["topic"], "snippet": r["course"], **r})
    for r in db.q("""SELECT i.topic_id, i.kind, i.title, i.body, i.latex, t.title topic FROM items i
                     JOIN topics t ON t.id=i.topic_id WHERE (i.title LIKE ? OR i.body LIKE ? OR i.latex LIKE ?)
                     AND """ + vis("t", uid) + " LIMIT ?",
                  (like, like, like, limit)):
        out.append({"type": r["kind"], "title": r["title"], "snippet": r["body"], "latex": r["latex"],
                    "topic_id": r["topic_id"], "topic": r["topic"]})
    for r in db.q("""SELECT f.topic_id, f.front, f.back_text, f.back_latex, t.title topic FROM flashcards f
                     JOIN topics t ON t.id=f.topic_id WHERE (f.front LIKE ? OR f.back_text LIKE ?) AND """ + vis("t", uid) + " LIMIT ?",
                  (like, like, limit)):
        out.append({"type": "flashcard", "title": r["front"], "snippet": r["back_text"], "latex": r["back_latex"],
                    "topic_id": r["topic_id"], "topic": r["topic"]})
    for r in db.q("""SELECT p.topic_id, p.title, p.question, t.title topic FROM problems p
                     JOIN topics t ON t.id=p.topic_id WHERE (p.title LIKE ? OR p.question LIKE ?) AND """ + vis("t", uid) + " LIMIT ?",
                  (like, like, limit)):
        out.append({"type": "problem", "title": r["title"], "snippet": r["question"], "topic_id": r["topic_id"],
                    "topic": r["topic"]})
    return out[:limit]


# ---------------------------------------------------------------- AI bridge
JSON_SCHEMA_HINT = """{
  "topic": "<short topic title>",
  "flashcards": [
    {"front": "<question or concept>", "back_latex": "<KaTeX formula, may be empty>", "back_text": "<short explanation>"}
  ],
  "problems": [
    {
      "level": "beginner|intermediate|advanced",
      "title": "<short title>",
      "question": "<exam-style question; inline math as $...$>",
      "given": ["<given value 1>", "<given value 2>"],
      "answer": "<final answer with unit>",
      "angle_mode": "Deg",
      "steps": [
        {"text": "<what this step does>", "latex": "<formula used, KaTeX>", "casio_expr": "<plain arithmetic, see rules>", "unit": "<unit>"}
      ]
    }
  ]
}"""


def build_prompt(course: str, topic: str, slide_title: str, text: str, n_questions: int = 5) -> str:
    text = re.sub(r"\n{3,}", "\n\n", text.strip())
    return f"""You are an experienced university exam writer for the engineering course "{course}".
Using ONLY the lecture slide content below (topic: "{topic}", slide: "{slide_title}"), create:
- {n_questions} exam-style NUMERICAL problems with full step-by-step solutions, and
- 6 flashcards covering the key definitions, laws and formulas.

Rules:
1. Reply with ONE valid JSON object only. No markdown fences, no commentary.
2. Use KaTeX-compatible LaTeX in "latex"/"back_latex" fields (use \\\\ce{{...}} for chemical equations). Escape backslashes for JSON.
3. Every numeric step must contain "casio_expr": a plain arithmetic expression that reproduces that step's number,
   using only numbers, + - * / ^ ( ), sqrt(), sin(), cos(), tan(), asin(), acos(), atan(), ln(), log(), exp(), pi.
   Write scientific notation as 6.022e23 and 1.6e-19. Angles are in degrees. Put every numerator and denominator in brackets.
   The app converts it to Casio fx-82MS key presses, so never use variables in casio_expr.
4. Use SI units and 3 significant figures in final answers. Questions and solutions in English.
5. Give every problem a "level" and mix them (about a third each, easiest first):
   beginner = one formula, one step; intermediate = 2-3 steps or two ideas combined;
   advanced = a multi-step exam question that links several concepts.

JSON format:
{JSON_SCHEMA_HINT}

--- LECTURE SLIDE CONTENT ---
{text}
--- END ---"""


def _extract_json(raw: str) -> Any:
    raw = raw.strip()
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.M).strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        start = min([i for i in (raw.find("{"), raw.find("[")) if i >= 0], default=-1)
        if start < 0:
            raise
        end = max(raw.rfind("}"), raw.rfind("]"))
        chunk = raw[start:end + 1]
        try:
            return json.loads(chunk)
        except json.JSONDecodeError:
            # common LLM mistake: single backslashes in LaTeX (\frac) -> escape them
            fixed = re.sub(r'(?<!\\)\\(?![\\"/bfnrtu])', r"\\\\", chunk)
            fixed = re.sub(r'(?<!\\)\\(?=[bfnrt][a-z])', r"\\\\", fixed)  # \frac \theta \beta \nu \rho...
            return json.loads(fixed)


class ImportError_(ValueError):
    pass


def import_pack(db: Database, raw: str | dict, topic_id: int | None = None, course: str | None = None,
                owner_id: int | None = None) -> dict:
    try:
        data = raw if isinstance(raw, (dict, list)) else _extract_json(raw)
    except json.JSONDecodeError as e:
        raise ImportError_(f"JSON okunamadı: {e}") from e
    if isinstance(data, list):
        data = {"problems": [d for d in data if "question" in d], "flashcards": [d for d in data if "front" in d]}
    if not isinstance(data, dict):
        raise ImportError_("JSON bir nesne olmalı")
    cards = data.get("flashcards") or []
    probs = data.get("problems") or data.get("questions") or []
    if not cards and not probs:
        raise ImportError_("JSON içinde 'flashcards' veya 'problems' bulunamadı")
    if topic_id is None:
        cid = db.get_or_create_course(course or "AI Generated", "🤖")
        topic_id = db.create_topic(cid, data.get("topic") or "AI question pack", "AI import", "", "", origin="ai",
                                   owner_id=owner_id)
    elif not db.one("SELECT id FROM topics WHERE id=?", (topic_id,)):
        raise ImportError_("Konu bulunamadı")
    n_c = n_p = 0
    errors: list[str] = []
    for c in cards:
        front = (c.get("front") or c.get("question") or "").strip()
        if not front:
            continue
        db.add_flashcard(topic_id, front, c.get("back_latex") or c.get("latex") or "",
                         c.get("back_text") or c.get("back") or c.get("answer") or "", "ai")
        n_c += 1
    for i, p in enumerate(probs, 1):
        q = (p.get("question") or "").strip()
        if not q:
            errors.append(f"problem {i}: 'question' eksik")
            continue
        p = dict(p)
        p.setdefault("title", f"AI problem {i}")
        given = p.get("given") or []
        p["given"] = [given] if isinstance(given, str) else given
        steps = p.get("steps") or p.get("solution") or []
        if isinstance(steps, str):
            steps = [{"text": steps}]
        steps = [s if isinstance(s, dict) else {"text": str(s)} for s in steps]
        p["steps"] = enrich_steps(steps, p.get("angle_mode", "Deg"))
        p["level"] = level_norm(p.get("level") or p.get("difficulty")) or level_guess(p["steps"])
        for s in p["steps"]:
            if s.get("casio_error"):
                errors.append(f"{p['title']}: casio_expr çevrilemedi ({s['casio_error']})")
        value = final_value(p["steps"], p.get("angle_mode") or "Deg")[0]
        if not answer_ok(p.get("answer", ""), value):
            errors.append(f"{p['title']}: cevap ({p.get('answer', '')}) adımların sonucuyla ({value:.4g}) uyuşmuyor, "
                          "soru alınmadı")
            continue
        db.add_problem(topic_id, p, "ai")
        n_p += 1
    return {"topic_id": topic_id, "flashcards": n_c, "problems": n_p, "warnings": errors}
