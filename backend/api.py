"""FastAPI backend. Serves the single-page UI from /static and a JSON API under /api."""
from __future__ import annotations

import json
import os
import platform
import re
import shutil
import subprocess
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import Body, Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response as RawResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from core import auth, config, finals, lessons, limits, logins, usage, userkeys, vision
from core.casio import CasioError, convert, enrich_steps
from core.db import Database
from core.generators import catalog as gen_catalog
from core.generators import generate as gen_generate
from core.images import IMAGE_EXT, ImageError
from core.service import (ImportError_, apply_ocr, build_prompt, grade_answer, import_pack, ingest_document, library,
                          ingest_images, problem_row, save_generated, search, seed_samples, subtopics,
                          topic_detail, vis, owner_for, can_see, can_edit, apply_vision, pool_topic_ids,
                          more_from_pool, answer_ok)

import mimetypes  # noqa: E402
mimetypes.add_type("application/manifest+json", ".webmanifest")

ALLOWED_EXT = {".pdf", ".pptx", ".docx", ".md", ".txt", ".html"}


class CourseIn(BaseModel):
    name: str
    icon: str = "📘"


class TopicPatch(BaseModel):
    title: str | None = None
    course_id: int | None = None
    summary: str | None = None


class ReviewIn(BaseModel):
    grade: int  # 0 = again, 1 = hard, 2 = good/easy


class ExportIn(BaseModel):
    topic_ids: list[int]
    page: str = "ipad"
    include_problems: bool = True
    title: str | None = None


class GenerateIn(BaseModel):
    keys: list[str] | None = None
    levels: list[str] | None = None
    course: str | None = None
    count: int = 5
    topic_id: int | None = None
    seed: int | None = None


def _levels(v: list[str] | None) -> list[str]:
    from core.levels import norm
    return sorted({x for x in (norm(i) for i in v or []) if x})


class ExamStartIn(BaseModel):
    topic_ids: list[int] = []
    courses: list[str] = []
    levels: list[str] = []   # beginner / intermediate / advanced; empty = all
    count: int = 8
    minutes: int = 30
    fresh: int = 0          # how many brand-new generated questions to mix in
    title: str | None = None
    spread: bool = False    # take questions from every chosen topic in turn (final mock exams)


class ExamSubmitIn(BaseModel):
    answers: dict[str, str] = {}


class LoginIn(BaseModel):
    username: str
    password: str


class SetupIn(BaseModel):
    username: str
    password: str
    display_name: str = ""


# write endpoints any signed-in member may call; every other POST/PATCH/DELETE edits shared content → admin only
# members may also upload / edit / delete content in their own private space (ownership checked in the handlers)
MEMBER_WRITES = re.compile(r"^/api/(auth/.*|flashcards/\d+/review|exams|exams/\d+/submit|export|clipboard|reveal|generate"
                           r"|upload|upload-images|topics/\d+|topics/\d+/ocr|import|flashcards|flashcards/\d+"
                           r"|problems/\d+|problems/more|topics/\d+/analyze|lessons|study-sessions)$")
MAX_UPLOAD_MB = 60


class UserIn(BaseModel):
    username: str
    password: str
    role: str = "member"
    display_name: str = ""
    note: str = ""


class UserPatch(BaseModel):
    active: bool | None = None
    role: str | None = None
    password: str | None = None
    display_name: str | None = None
    note: str | None = None


class PasswordIn(BaseModel):
    old: str
    new: str


COOKIE = "sf_session"
WEB = config.web_mode()
SECURE_COOKIE = WEB and os.environ.get("SF_INSECURE_COOKIE") != "1"  # tests over plain http only
OPEN_PATHS = {"/api/health", "/api/auth/status", "/api/auth/login", "/api/auth/setup", "/api/auth/logout"}


class FlashcardIn(BaseModel):
    topic_id: int
    front: str
    back_latex: str = ""
    back_text: str = ""


def create_app(db_path: str | Path | None = None, seed: bool = True, db_url: str | None = None) -> FastAPI:
    db = Database(db_path, url=db_url)
    if seed:
        seed_samples(db)
    auth.init(db)
    limits.init(db)
    userkeys.init(db)
    lessons.init(db)
    usage.init(db)
    logins.init(db)
    try:
        from core import builtin_lessons
        builtin_lessons.seed(db)
    except Exception as e:  # noqa: BLE001 - a bad seed must never stop the site
        print("builtin lessons:", e)
    # online: no public API map (/docs, /redoc, /openapi.json)
    app = FastAPI(title="StudyForge", version="1.2.0",
                  **({"docs_url": None, "redoc_url": None, "openapi_url": None} if WEB else {}))
    app.state.db = db

    # ------------------------------------------------------------ auth gate
    @app.middleware("http")
    async def require_login(request: Request, call_next):
        path = request.url.path
        if path.startswith("/api/") and path not in OPEN_PATHS:
            user = auth.user_for_token(db, request.cookies.get(COOKIE))
            if not user:
                return JSONResponse({"detail": "Giriş gerekli"}, status_code=401)
            admin_only = path.startswith("/api/admin/") or (
                request.method not in ("GET", "HEAD", "OPTIONS") and not MEMBER_WRITES.match(path))
            if admin_only and user["role"] != "admin":
                return JSONResponse({"detail": "Bu işlem için yönetici yetkisi gerekli"}, status_code=403)
            request.state.user = user
            resp = await call_next(request)
            if resp.status_code < 400:
                usage.track(db, user["id"], request.method, path)
            return resp
        return await call_next(request)

    # ------------------------------------------------------------ security headers
    SEC_HEADERS = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "same-origin",
        "Permissions-Policy": "geolocation=(), microphone=(), payment=()",
        # only rules that cannot break the page: no framing, no plugins, no foreign <base>/<form> targets
        "Content-Security-Policy": "frame-ancestors 'none'; object-src 'none'; base-uri 'self'; form-action 'self'",
    }
    if WEB:
        SEC_HEADERS["Strict-Transport-Security"] = "max-age=31536000"

    @app.middleware("http")  # registered last → outermost, so 401/403 replies get the headers too
    async def security_headers(request: Request, call_next):
        resp = await call_next(request)
        for k, v in SEC_HEADERS.items():
            resp.headers.setdefault(k, v)
        if request.url.path.startswith("/api/") and "Cache-Control" not in resp.headers:
            resp.headers["Cache-Control"] = "no-store"
        elif "Cache-Control" not in resp.headers and not request.url.path.startswith("/static/vendor/"):
            # app files: browser keeps them but asks every time (ETag → 304), so after a deploy no page mixes
            # a new index.html with an old app.js
            resp.headers["Cache-Control"] = "no-cache"
        return resp

    def current_user(request: Request) -> dict:
        return request.state.user

    def uid_of(user: dict) -> int | None:
        return owner_for(user)  # admins see shared content; members shared + their own

    def need_see(topic_id: int, user: dict) -> None:
        if not can_see(db, topic_id, uid_of(user)):
            raise HTTPException(404, "Konu bulunamadı")

    def need_edit(topic_id: int, user: dict) -> None:
        need_see(topic_id, user)
        if not can_edit(db, topic_id, user):
            raise HTTPException(403, "Bu konu senin alanında değil")

    def _set_cookie(resp: Response, token: str) -> None:
        resp.set_cookie(COOKIE, token, httponly=True, samesite="strict", secure=SECURE_COOKIE, max_age=auth.SESSION_DAYS * 86400, path="/")

    def _log_login(request: Request, user: dict, token: str) -> None:
        ip = logins.client_ip(request.headers, request.client.host if request.client else "", WEB)
        logins.record(db, user["id"], token, ip, request.headers.get("user-agent", ""))

    @app.get("/api/auth/status")
    def auth_status(request: Request):
        return {"needs_setup": auth.needs_setup(db), "user": auth.user_for_token(db, request.cookies.get(COOKIE))}

    @app.post("/api/auth/setup")
    def auth_setup(s_: SetupIn, request: Request, response: Response):
        if not auth.needs_setup(db):
            raise HTTPException(403, "Yönetici hesabı zaten oluşturulmuş")
        try:
            auth.create_user(db, s_.username, s_.password, "admin", s_.display_name, "İlk yönetici")
            token, user = auth.login(db, s_.username, s_.password)
        except auth.AuthError as e:
            raise HTTPException(400, str(e)) from e
        _log_login(request, user, token)
        _set_cookie(response, token)
        return {"user": user}

    @app.post("/api/auth/login")
    def auth_login(l_: LoginIn, request: Request, response: Response):
        try:
            token, user = auth.login(db, l_.username, l_.password)
        except auth.AuthError as e:
            raise HTTPException(401, str(e)) from e
        _log_login(request, user, token)
        _set_cookie(response, token)
        return {"user": user}

    @app.post("/api/auth/logout")
    def auth_logout(request: Request, response: Response):
        auth.logout(db, request.cookies.get(COOKIE))
        response.delete_cookie(COOKIE, path="/")
        return {"ok": True}

    @app.post("/api/auth/password")
    def auth_password(p_: PasswordIn, request: Request, user: dict = Depends(current_user)):
        try:
            auth.change_own_password(db, user["id"], p_.old, p_.new, request.cookies.get(COOKIE))
        except auth.AuthError as e:
            raise HTTPException(400, str(e)) from e
        return {"ok": True}

    # own Gemini key (optional): used first for this member's photo reading, removes the daily AI limit
    @app.get("/api/auth/gemini-key")
    def my_key(user: dict = Depends(current_user)):
        return dict(userkeys.status(db, user["id"]), shared=vision.available())

    @app.post("/api/auth/gemini-key")
    def set_key(payload: dict[str, Any] = Body(...), user: dict = Depends(current_user)):
        key = str(payload.get("key") or "").strip()
        if not re.fullmatch(r"[A-Za-z0-9_\-]{20,200}", key):
            raise HTTPException(400, "Bu bir Gemini API anahtarına benzemiyor (genelde AIza ile başlar).")
        try:
            ok = vision.check_key(key)
        except vision.VisionError as e:
            raise HTTPException(503, str(e)) from e
        if not ok:
            raise HTTPException(400, "Google bu anahtarı kabul etmedi. Doğru kopyaladığından emin ol.")
        userkeys.save(db, user["id"], key)
        return userkeys.status(db, user["id"])

    @app.delete("/api/auth/gemini-key")
    def del_key(user: dict = Depends(current_user)):
        userkeys.remove(db, user["id"])
        return userkeys.status(db, user["id"])

    # ------------------------------------------------------------ admin panel
    @app.get("/api/admin/users")
    def admin_users():
        seen = logins.summary(db)
        return [dict(auth.public(u), usage=limits.usage(db, u["id"]), logins=seen.get(u["id"]))
                for u in db.q("SELECT * FROM users ORDER BY role, LOWER(username)")]

    @app.get("/api/admin/users/{uid}/logins")
    def admin_user_logins(uid: int):
        return logins.for_user(db, uid)

    @app.get("/api/admin/ai-limits")
    def admin_ai_limits():
        return limits.shared_ai_usage(db)

    @app.post("/api/admin/ai-limits")
    def admin_set_ai_limits(payload: dict[str, Any] = Body(...)):
        for k, hi in (("member_per_day", 200), ("site_per_day", 2000)):
            if k in payload:
                try:
                    v = max(0, min(hi, int(payload[k])))
                except (TypeError, ValueError) as e:
                    raise HTTPException(400, "Sayı gir") from e
                limits.set_setting(db, k.replace("member_per_day", "member_ai_per_day")
                                   .replace("site_per_day", "site_ai_per_day"), v)
        return limits.shared_ai_usage(db)

    @app.post("/api/admin/users")
    def admin_create(u: UserIn):
        try:
            return auth.create_user(db, u.username, u.password, u.role, u.display_name, u.note)
        except auth.AuthError as e:
            raise HTTPException(400, str(e)) from e

    @app.patch("/api/admin/users/{uid}")
    def admin_update(uid: int, p_: UserPatch, user: dict = Depends(current_user)):
        try:
            return auth.update_user(db, uid, user["id"], **p_.model_dump())
        except auth.AuthError as e:
            raise HTTPException(400, str(e)) from e

    @app.delete("/api/admin/users/{uid}")
    def admin_delete(uid: int, user: dict = Depends(current_user)):
        try:
            auth.delete_user(db, uid, user["id"])
        except auth.AuthError as e:
            raise HTTPException(400, str(e)) from e
        logins.forget_user(db, uid)
        return {"ok": True}

    @app.get("/api/my-usage")
    def my_usage(user: dict = Depends(current_user)):
        if not limits.is_limited(user):
            return {"limited": False}
        return dict(limits.usage(db, user["id"]), limited=True, doc_mb=limits.DOC_MB, photo_mb=limits.PHOTO_MB,
                    photos_per_upload=limits.PHOTOS_PER_UPLOAD, ai_today=limits.ai_today(db, user["id"]),
                    ai_per_day=limits.member_ai_per_day(db), own_key=userkeys.status(db, user["id"])["has_key"])

    def _limit(fn, *a):
        try:
            fn(*a)
        except limits.LimitError as e:
            raise HTTPException(e.status, str(e)) from e

    # ------------------------------------------------------------ meta
    @app.get("/api/health")
    def health():
        if WEB:
            return {"ok": True, "platform": "web", "web": True, "ai_photos": vision.available()}
        return {"ok": True, "platform": sys.platform, "python": platform.python_version(), "db": db.path, "web": False}

    # ------------------------------------------------------------ library
    @app.get("/api/library")
    def get_library(user: dict = Depends(current_user)):
        return library(db, uid_of(user), show_empty=user["role"] == "admin")

    @app.post("/api/courses")
    def add_course(c: CourseIn):
        return {"id": db.get_or_create_course(c.name, c.icon)}

    @app.delete("/api/courses/{course_id}")
    def delete_course(course_id: int):
        with db.tx() as c:
            c.execute("DELETE FROM courses WHERE id=?", (course_id,))
        return {"ok": True}

    @app.get("/api/topics/{topic_id}")
    def get_topic(topic_id: int, user: dict = Depends(current_user)):
        t = topic_detail(db, topic_id, uid_of(user))
        if not t:
            raise HTTPException(404, "Konu bulunamadı")
        t["can_edit"] = can_edit(db, topic_id, user)
        t["photo_count"] = len(t["images"])
        if not t["can_edit"]:
            t["images"] = []  # photos stay with the uploader; others only get the extracted content
        return t

    @app.patch("/api/topics/{topic_id}")
    def patch_topic(topic_id: int, p: TopicPatch, user: dict = Depends(current_user)):
        need_edit(topic_id, user)
        if p.course_id is not None and not db.one("SELECT id FROM courses WHERE id=?", (p.course_id,)):
            raise HTTPException(400, "Ders bulunamadı")
        fields = {k: v for k, v in p.model_dump().items() if v is not None}
        if fields:
            sets = ", ".join(f"{k}=?" for k in fields)
            with db.tx() as c:
                c.execute(f"UPDATE topics SET {sets} WHERE id=?", (*fields.values(), topic_id))
        return get_topic(topic_id, user)

    @app.delete("/api/topics/{topic_id}")
    def delete_topic(topic_id: int, user: dict = Depends(current_user)):
        need_edit(topic_id, user)
        with db.tx() as c:
            c.execute("DELETE FROM topics WHERE id=?", (topic_id,))
        return {"ok": True}

    @app.get("/api/topics/{topic_id}/markdown")
    def topic_markdown(topic_id: int, user: dict = Depends(current_user)):
        r = db.one(f"SELECT markdown FROM topics t WHERE t.id=? AND {vis('t', uid_of(user))}", (topic_id,))
        if not r:
            raise HTTPException(404)
        return {"markdown": r["markdown"] or ""}

    @app.get("/api/search")
    def do_search(q: str = "", user: dict = Depends(current_user)):
        return search(db, q, uid=uid_of(user))

    @app.post("/api/reset-samples")
    def reset_samples():
        return {"topic_ids": seed_samples(db, force=True)}

    # ------------------------------------------------------------ upload / parse
    @app.post("/api/upload")
    async def upload(file: UploadFile = File(...), course: str = Form("Uncategorized"), title: str = Form(""),
                     user: dict = Depends(current_user)):
        ext = Path(file.filename or "").suffix.lower()
        if ext not in ALLOWED_EXT:
            raise HTTPException(400, f"Desteklenmeyen dosya türü: {ext or '?'} (PDF, PPTX, DOCX, MD, TXT)")
        _limit(limits.check_before, db, user)
        max_mb = limits.DOC_MB if limits.is_limited(user) else MAX_UPLOAD_MB
        safe = re.sub(r"[^\w.\- ]", "_", Path(file.filename).name)
        dest = config.uploads_dir() / f"{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}-{safe}"
        with dest.open("wb") as fh:
            shutil.copyfileobj(file.file, fh)
        size = dest.stat().st_size
        if size > max_mb * 1024 * 1024:
            dest.unlink(missing_ok=True)
            raise HTTPException(413, f"Dosya çok büyük: {size / 1048576:.1f} MB (en fazla {max_mb} MB)")
        try:
            limits.check_size(db, user, size)
        except limits.LimitError as e:
            dest.unlink(missing_ok=True)
            raise HTTPException(e.status, str(e)) from e
        try:
            res = ingest_document(db, dest, course, title.strip() or None, owner_id=owner_for(user))
            if ext == ".pdf":
                size += _scanned_pages(dest, res["topic_id"])
            limits.record(db, user, res["topic_id"], size)
        except Exception as e:  # noqa: BLE001
            raise HTTPException(422, f"Dosya ayrıştırılamadı: {e}") from e
        finally:
            if WEB:  # online: keep only the extracted content, never the file itself
                dest.unlink(missing_ok=True)
        return res

    def _scanned_pages(pdf: Path, topic_id: int, max_pages: int = 20) -> int:
        """A scanned PDF (pictures of pages, no text layer): keep page images so the AI can read them like photos."""
        slides = db.q("SELECT id, page_no, clean_text FROM slides WHERE topic_id=? ORDER BY page_no", (topic_id,))
        if not slides or sum(len((s["clean_text"] or "").strip()) for s in slides) > 25 * len(slides):
            return 0
        import fitz  # pymupdf
        from core.images import normalize
        added = 0
        with fitz.open(str(pdf)) as doc:
            for s in slides[:max_pages]:
                if s["page_no"] - 1 >= doc.page_count:
                    continue
                pix = doc[s["page_no"] - 1].get_pixmap(dpi=150)
                data, w, h = normalize(pix.tobytes("png"))
                with db.tx() as c:
                    c.execute("INSERT INTO images(topic_id, slide_id, filename, mime, width, height, data) "
                              "VALUES (?,?,?,?,?,?,?)", (topic_id, s["id"], f"sayfa-{s['page_no']}.jpg", "image/jpeg",
                                                         w, h, data))
                added += len(data)
        return added

    @app.post("/api/upload-images")
    async def upload_images(files: list[UploadFile] = File(...), course: str = Form("Uncategorized"),
                            title: str = Form(""), user: dict = Depends(current_user)):
        """Whiteboard / notebook photos → one topic, one page per photo (OCR text arrives via /ocr)."""
        limited = limits.is_limited(user)
        max_n, max_mb = (limits.PHOTOS_PER_UPLOAD, limits.PHOTO_MB) if limited else (40, 25)
        if len(files) > max_n:
            raise HTTPException(400, f"Tek seferde en fazla {max_n} fotoğraf yükleyebilirsin ({len(files)} seçildi)")
        _limit(limits.check_before, db, user)
        got = []
        for f in files:
            ext = Path(f.filename or "").suffix.lower()
            if ext not in IMAGE_EXT and not (f.content_type or "").startswith("image/"):
                raise HTTPException(400, f"Resim değil: {f.filename}")
            raw = await f.read()
            if len(raw) > max_mb * 1024 * 1024:
                raise HTTPException(413, f"Fotoğraf çok büyük (en fazla {max_mb} MB): {f.filename}")
            got.append((Path(f.filename or "foto.jpg").name, raw))
        try:
            from core.images import normalize
            prepared = [(name, normalize(raw)) for name, raw in got]  # stored size = compressed JPEGs
        except (ImageError, ValueError) as e:
            raise HTTPException(422, str(e)) from e
        size = sum(len(n[0]) for _, n in prepared)
        _limit(limits.check_size, db, user, size)
        try:
            res = ingest_images(db, got, course, title.strip() or None, owner_id=owner_for(user), prepared=prepared)
        except (ImageError, ValueError) as e:
            raise HTTPException(422, str(e)) from e
        limits.record(db, user, res["topic_id"], size)
        return res

    @app.post("/api/topics/{topic_id}/ocr")
    def topic_ocr(topic_id: int, payload: dict[str, Any] = Body(...), user: dict = Depends(current_user)):
        need_edit(topic_id, user)
        texts = payload.get("texts") or {}
        if not isinstance(texts, dict):
            raise HTTPException(400, "'texts' {slide_id: metin} olmalı")
        conf = payload.get("conf") if isinstance(payload.get("conf"), dict) else {}
        conf = {int(k): float(v) for k, v in conf.items() if isinstance(v, (int, float))}
        return apply_ocr(db, topic_id, {int(k): str(v)[:20000] for k, v in texts.items()}, conf)

    def _ai_start(user: dict) -> tuple[str | None, dict]:
        """Which Gemini key to use for this user (own first) and check the limits that apply."""
        own_key = userkeys.get(db, user["id"])
        if not own_key and not vision.available():
            raise HTTPException(503, "Yapay zekâ henüz açılmadı. Menüden kendi Gemini anahtarını "
                                     "ekleyebilir ya da yöneticiye haber verebilirsin.")
        prefs = userkeys.settings(db, user["id"]) if own_key else dict(userkeys.DEFAULTS)
        if not own_key:
            _limit(limits.check_ai, db, user)
        elif prefs["daily_cap"] and limits.own_ai_today(db, user["id"]) >= prefs["daily_cap"]:
            raise HTTPException(429, f"Kendine koyduğun günlük sınıra ulaştın ({prefs['daily_cap']} okuma). "
                                     "Menüden “Gemini anahtarım” kısmında değiştirebilirsin.")
        return own_key, prefs

    def _ai_done(user: dict, own_key: str | None) -> None:
        if own_key:
            limits.record_own_ai(db, user)
        else:
            limits.record_ai(db, user)

    def _ai_error(e: "vision.VisionError", own: bool) -> str:
        who = "Kendi Gemini anahtarının" if own else "Ortak Gemini anahtarının (herkes aynı kotayı kullanıyor)"
        if e.kind == "quota_day":
            tip = (" İstersen menüden “Gemini anahtarım” kısmında daha hafif Hidrojen moduna geç."
                   if own else " Beklemek istemezsen menüden “Gemini anahtarım” ile kendi ücretsiz anahtarını ekle, hemen devam edersin.")
            return f"⛔ {who} günlük ücretsiz Gemini limiti doldu. Google limiti her gece sıfırlıyor; yaklaşık saat {limits.reset_hint()}'da tekrar açılır.{tip}"
        if e.kind == "quota_min":
            return f"⏳ {who} dakikalık Gemini limiti doldu. Yaklaşık {max(10, e.wait)} saniye sonra tekrar dene."
        if e.kind == "invalid":
            return ("🔑 Kendi Gemini anahtarın çalışmadı (silinmiş ya da yanlış olabilir). Menüden “Gemini anahtarım” kısmında kontrol et."
                    if own else "🔑 Ortak Gemini anahtarı çalışmıyor. Yöneticiye haber ver.")
        return str(e)

    @app.get("/api/auth/ai-settings")
    def get_ai_settings(user: dict = Depends(current_user)):
        own = userkeys.status(db, user["id"])["has_key"]
        return {"settings": userkeys.settings(db, user["id"]), "modes": vision.MODES, "own_key": own,
                "used_today": limits.own_ai_today(db, user["id"]) if own else limits.ai_today(db, user["id"]),
                "shared_per_day": limits.member_ai_per_day(db) if limits.is_limited(user) else None}

    @app.post("/api/auth/ai-settings")
    def set_ai_settings(payload: dict[str, Any] = Body(...), user: dict = Depends(current_user)):
        return {"settings": userkeys.save_settings(db, user["id"], payload)}

    @app.post("/api/topics/{topic_id}/analyze")
    def topic_analyze(topic_id: int, user: dict = Depends(current_user)):
        """Read the topic's photos with the AI: topic name, formulas, definitions, level-matched questions."""
        need_edit(topic_id, user)
        own_key, prefs = _ai_start(user)
        rows = db.q("SELECT i.data FROM images i JOIN slides s ON s.id=i.slide_id WHERE i.topic_id=? "
                    "ORDER BY s.page_no", (topic_id,))
        texts = [] if rows else [r["clean_text"] or "" for r in db.q(
            "SELECT clean_text FROM slides WHERE topic_id=? ORDER BY page_no", (topic_id,))]
        if not rows and sum(len(t.strip()) for t in texts) < 40:
            raise HTTPException(400, "Bu konuda okunacak fotoğraf ya da metin yok")
        course = db.one("SELECT c.name FROM topics t JOIN courses c ON c.id=t.course_id WHERE t.id=?", (topic_id,))
        cname = course["name"] if course else ""
        try:
            kw = dict(key=own_key, mode=prefs["mode"], questions=prefs["questions"])
            res = (vision.analyze([bytes(r["data"]) for r in rows], cname, **kw) if rows
                   else vision.analyze_text(texts, cname, **kw))
        except vision.VisionError as e:
            raise HTTPException(429 if e.kind.startswith("quota") else 502, _ai_error(e, bool(own_key))) from e
        _ai_done(user, own_key)
        return apply_vision(db, topic_id, res, keep_text=not rows)

    # ------------------------------------------------------------ lessons (konu anlatımı) + study sessions
    _generating: set[str] = set()

    @app.get("/api/lessons")
    def lesson_list(q: str = ""):
        return {"lessons": lessons.listing(db), "match": lessons.find(db, q) if q.strip() else None}

    @app.get("/api/lessons/{lesson_id}")
    def lesson_get(lesson_id: int):
        les = lessons.get(db, lesson_id)
        if not les:
            raise HTTPException(404, "Anlatım bulunamadı")
        return les

    @app.post("/api/lessons")
    def lesson_make(payload: dict[str, Any] = Body(...), user: dict = Depends(current_user)):
        """Ready lesson for this topic if anyone made one before (no AI used), otherwise generate and keep it."""
        topic = str(payload.get("topic") or "").strip()[:120]
        found = lessons.find(db, topic)
        if not found["key"] or len(found["key"]) < 3:
            raise HTTPException(400, "Konunun adını yaz (ör. iş güç enerji)")
        if found["lesson"]:
            return {"id": found["lesson"]["id"], "reused": True}
        if found["key"] in _generating:
            raise HTTPException(409, "Bu konunun anlatımı şu an hazırlanıyor, 1-2 dakika sonra tekrar aç.")
        own_key, prefs = _ai_start(user)
        _generating.add(found["key"])
        try:
            course = str(payload.get("course") or "").strip()[:60]
            data = vision.lesson(topic, course, lessons.context_for(db, found["key"]), key=own_key, mode=prefs["mode"])
            again = lessons.find(db, topic)["lesson"]  # someone else finished first
            if again:
                return {"id": again["id"], "reused": True}
            lid = lessons.save(db, found["key"], data, user["id"], course or None)
        except vision.VisionError as e:
            raise HTTPException(429 if e.kind.startswith("quota") else 502, _ai_error(e, bool(own_key))) from e
        finally:
            _generating.discard(found["key"])
        _ai_done(user, own_key)
        return {"id": lid, "reused": False}

    @app.delete("/api/lessons/{lesson_id}")
    def lesson_delete(lesson_id: int):  # admin only (middleware): to regenerate a poor lesson
        r = db.one("SELECT topic_id FROM lessons WHERE id=?", (lesson_id,))
        with db.tx() as c:
            c.execute("DELETE FROM lessons WHERE id=?", (lesson_id,))
            if r and r["topic_id"]:
                c.execute("DELETE FROM topics WHERE id=?", (r["topic_id"],))
        return {"ok": True}

    @app.post("/api/study-sessions")
    def study_record(payload: dict[str, Any] = Body(...), user: dict = Depends(current_user)):
        pid = payload.get("problem_id")
        if pid is not None:
            try:
                pid = int(pid)
            except (TypeError, ValueError) as e:
                raise HTTPException(400, "problem_id") from e
            row = db.one("SELECT topic_id FROM problems WHERE id=?", (pid,))
            if not row or not (can_see(db, row["topic_id"], uid_of(user)) or db.one(
                    "SELECT 1 FROM topics WHERE id=? AND COALESCE(share,1)=1 AND pool_key IS NOT NULL", (row["topic_id"],))):
                raise HTTPException(404, "Soru bulunamadı")
        return {"id": lessons.record(db, user["id"], dict(payload, problem_id=pid))}

    @app.get("/api/study-sessions/mine")
    def study_mine(user: dict = Depends(current_user)):
        return lessons.mine(db, user["id"])

    @app.get("/api/finals")
    def finals_overview(user: dict = Depends(current_user)):
        return finals.overview(db, user["id"])

    @app.get("/api/admin/study")
    def admin_study():
        return lessons.admin_overview(db)

    @app.get("/api/admin/usage")
    def admin_usage(days: int = 30, admins: bool = False):
        return usage.overview(db, days, include_admins=admins)

    @app.get("/api/images/{image_id}")
    def get_image(image_id: int, user: dict = Depends(current_user)):
        r = db.one(f"SELECT i.mime, i.data, i.topic_id FROM images i JOIN topics t ON t.id=i.topic_id WHERE i.id=? "
                   f"AND {vis('t', uid_of(user))}", (image_id,))
        if not r or not can_edit(db, r["topic_id"], user):
            raise HTTPException(404)
        return RawResponse(bytes(r["data"]), media_type=r["mime"] or "image/jpeg",
                           headers={"Cache-Control": "private, max-age=86400"})

    # ------------------------------------------------------------ AI bridge
    @app.get("/api/prompt")
    def prompt(topic_id: int, slide_id: int | None = None, n: int = 5, user: dict = Depends(current_user)):
        t = topic_detail(db, topic_id, uid_of(user))
        if not t:
            raise HTTPException(404, "Konu bulunamadı")
        if slide_id:
            sl = next((s for s in t["slides"] if s["id"] == slide_id), None)
            if not sl:
                raise HTTPException(404, "Slayt bulunamadı")
            text, stitle = sl["clean_text"], sl["title"] or f"Slide {sl['page_no']}"
        else:
            text = "\n\n".join(s["clean_text"] for s in t["slides"]) or "\n".join(
                f"{i['title']}: {i['body']} {i['latex']}" for i in t["items"])
            stitle = "all slides"
        return {"prompt": build_prompt(t["course"], t["title"], stitle, text[:12000], max(1, min(n, 15)))}

    @app.post("/api/import")
    def do_import(payload: dict[str, Any] = Body(...), user: dict = Depends(current_user)):
        raw = payload.get("json") if "json" in payload else payload.get("data")
        if raw is None:
            raise HTTPException(400, "'json' alanı gerekli")
        tid = payload.get("topic_id")
        if tid is not None:
            try:
                tid = int(tid)
            except (TypeError, ValueError) as e:
                raise HTTPException(400, "topic_id sayı olmalı") from e
            need_edit(tid, user)
        try:
            return import_pack(db, raw, tid, payload.get("course"), owner_id=owner_for(user))
        except ImportError_ as e:
            raise HTTPException(422, str(e)) from e

    @app.post("/api/clipboard")
    def clipboard(payload: dict[str, str] = Body(...)):
        """Native copy for the macOS window (WKWebView sometimes blocks navigator.clipboard)."""
        text = payload.get("text", "")
        if sys.platform == "darwin" and shutil.which("pbcopy"):
            subprocess.run(["pbcopy"], input=text.encode("utf-8"), check=False)
            return {"ok": True, "method": "pbcopy"}
        return {"ok": False}

    # ------------------------------------------------------------ flashcards
    @app.get("/api/flashcards")
    def flashcards(topic_id: int | None = None, course_id: int | None = None, due_only: bool = False,
                   user: dict = Depends(current_user)):
        sql = ("SELECT f.id, f.topic_id, f.front, f.back_latex, f.back_text, f.origin, "
               "COALESCE(cp.box, 1) AS box, COALESCE(cp.reviews, 0) AS reviews, cp.last_reviewed, "
               "t.title AS topic, c.name AS course FROM flashcards f JOIN topics t ON t.id=f.topic_id "
               "JOIN courses c ON c.id=t.course_id "
               "LEFT JOIN card_progress cp ON cp.card_id=f.id AND cp.user_id=? WHERE ")
        args: list = [user["id"]]
        pool_ids: list[int] = []
        if topic_id and can_see(db, topic_id, uid_of(user)):
            pool_ids = pool_topic_ids(db, topic_id)
        if pool_ids:  # this topic's cards + anonymous cards from the shared pool
            sql += f"f.topic_id IN ({','.join('?' * (len(pool_ids) + 1))})"
            args += [topic_id, *pool_ids]
        else:
            sql += vis("t", uid_of(user))
            if topic_id:
                sql += " AND f.topic_id=?"
                args.append(topic_id)
        if course_id:
            sql += " AND t.course_id=?"
            args.append(course_id)
        if due_only:
            sql += " AND COALESCE(cp.box, 1) < 5"
        sql += " ORDER BY COALESCE(cp.box, 1) ASC, COALESCE(cp.last_reviewed,'') ASC, f.id ASC"
        rows = db.q(sql, args)
        for r in rows:
            if r["topic_id"] in pool_ids:
                r.update(topic="🌐 Ortak havuz", pool=True)
        return rows

    @app.post("/api/flashcards")
    def add_card(c: FlashcardIn, user: dict = Depends(current_user)):
        need_edit(c.topic_id, user)
        return {"id": db.add_flashcard(c.topic_id, c.front, c.back_latex, c.back_text, "manual")}

    @app.delete("/api/flashcards/{card_id}")
    def del_card(card_id: int, user: dict = Depends(current_user)):
        r = db.one("SELECT topic_id FROM flashcards WHERE id=?", (card_id,))
        if not r:
            raise HTTPException(404)
        need_edit(r["topic_id"], user)
        with db.tx() as c:
            c.execute("DELETE FROM flashcards WHERE id=?", (card_id,))
        return {"ok": True}

    @app.post("/api/flashcards/{card_id}/review")
    def review(card_id: int, r: ReviewIn, user: dict = Depends(current_user)):
        if not db.one(f"SELECT f.id FROM flashcards f JOIN topics t ON t.id=f.topic_id WHERE f.id=? "
                      f"AND {vis('t', uid_of(user))}", (card_id,)):
            raise HTTPException(404)
        cur = db.one("SELECT box FROM card_progress WHERE user_id=? AND card_id=?", (user["id"], card_id))
        old = cur["box"] if cur else 1
        box = 1 if r.grade <= 0 else (old if r.grade == 1 else min(5, old + 1))
        with db.tx() as c:
            c.execute("INSERT INTO card_progress(user_id, card_id, box, reviews, last_reviewed) VALUES (?,?,?,1,?) "
                      "ON CONFLICT(user_id, card_id) DO UPDATE SET box=excluded.box, "
                      "reviews=card_progress.reviews+1, last_reviewed=excluded.last_reviewed",
                      (user["id"], card_id, box, datetime.now().isoformat(timespec="seconds")))
        return {"id": card_id, "box": box}

    # ------------------------------------------------------------ practice
    @app.get("/api/problems")
    def problems(topic_id: int | None = None, pool: bool = True, user: dict = Depends(current_user)):
        sql = "SELECT p.*, t.title topic, t.pool_key FROM problems p JOIN topics t ON t.id=p.topic_id WHERE " + vis("t", uid_of(user))
        rows = db.q(sql + (" AND p.topic_id=?" if topic_id else "") + " ORDER BY p.id",
                    (topic_id,) if topic_id else ())
        out = [problem_row(r) for r in rows]
        if topic_id and pool and can_see(db, topic_id, uid_of(user)):
            ids = pool_topic_ids(db, topic_id)
            if ids:
                extra = db.q(f"SELECT p.*, t.pool_key FROM problems p JOIN topics t ON t.id=p.topic_id "
                             f"WHERE p.topic_id IN ({','.join('?' * len(ids))}) ORDER BY p.id", ids)
                out += [dict(problem_row(dict(r, topic="🌐 Ortak havuz")), pool=True) for r in extra]
        return out

    @app.post("/api/problems/more")
    def problem_more(payload: dict[str, Any] = Body(...), user: dict = Depends(current_user)):
        """“One more question” at a level: first an unused one from the topic and its shared pool (free);
        only if there is none, the AI writes one and it is saved so the next student gets it for free."""
        from core.levels import norm
        try:
            topic_id = int(payload.get("topic_id"))
        except (TypeError, ValueError):
            raise HTTPException(400, "topic_id gerekli") from None
        level = norm(payload.get("level"))
        if not level:
            raise HTTPException(400, "Seviye beginner, intermediate ya da advanced olmalı")
        need_see(topic_id, user)
        exclude = [x for x in payload.get("exclude") or [] if isinstance(x, int)][:500]
        hit = more_from_pool(db, topic_id, level, exclude)
        if hit:
            return {"problem": hit, "source": "pool"}
        t = db.one("SELECT t.title, t.owner_id, c.name course FROM topics t JOIN courses c ON c.id=t.course_id "
                   "WHERE t.id=?", (topic_id,))
        busy = f"more:{topic_id}:{level}"
        if busy in _generating:
            raise HTTPException(409, "Bu seviye için yeni soru şu an hazırlanıyor, birkaç saniye sonra tekrar dene.")
        own_key, prefs = _ai_start(user)
        _generating.add(busy)
        try:
            examples = [r for r in (problem_row(x) for x in db.q("SELECT * FROM problems WHERE topic_id=? ORDER BY id",
                                                                 (topic_id,))) if r["level"] == level]
            data = vision.more_problem(t["title"].replace("📖 ", ""), t["course"], level, examples,
                                       key=own_key, mode=prefs["mode"])
        except vision.VisionError as e:
            raise HTTPException(429 if e.kind.startswith("quota") else 502, _ai_error(e, bool(own_key))) from e
        finally:
            _generating.discard(busy)
        _ai_done(user, own_key)
        data = dict(data)
        given = data.get("given") or []
        data["given"] = [given] if isinstance(given, str) else [str(g) for g in given]
        steps = data.get("steps") if isinstance(data.get("steps"), list) else []
        data["steps"] = enrich_steps([s if isinstance(s, dict) else {"text": str(s)} for s in steps],
                                     data.get("angle_mode", "Deg"))
        pid = db.add_problem(topic_id, data, "ai-more")   # kept in this topic: shared topics feed everyone
        row = problem_row(db.one("SELECT p.*, t.title topic FROM problems p JOIN topics t ON t.id=p.topic_id WHERE p.id=?",
                                 (pid,)))
        bad = ("Yapay zekânın yazdığı soru hesaplanamadı" if row["answer_value"] is None else
               None if answer_ok(row["answer"], row["answer_value"]) else
               "Yapay zekânın yazdığı cevap kendi çözümüyle uyuşmadı, o yüzden soruyu almadık")
        if bad:   # unusable or wrong: don't keep it, don't teach it
            with db.tx() as c:
                c.execute("DELETE FROM problems WHERE id=?", (pid,))
            raise HTTPException(502, bad + ". Bir daha dene.")
        return {"problem": row, "source": "ai"}

    @app.delete("/api/problems/{pid}")
    def del_problem(pid: int, user: dict = Depends(current_user)):
        r = db.one("SELECT topic_id FROM problems WHERE id=?", (pid,))
        if not r:
            raise HTTPException(404)
        need_edit(r["topic_id"], user)
        with db.tx() as c:
            c.execute("DELETE FROM problems WHERE id=?", (pid,))
        return {"ok": True}

    @app.get("/api/topics/{topic_id}/subtopics")
    def get_subtopics(topic_id: int, user: dict = Depends(current_user)):
        need_see(topic_id, user)
        return subtopics(db, topic_id)

    # ------------------------------------------------------------ offline generators
    @app.get("/api/generators")
    def generators():
        return gen_catalog()

    @app.post("/api/generate")
    def generate(g: GenerateIn, user: dict = Depends(current_user)):
        try:
            probs = gen_generate(g.keys, g.course, g.count, g.seed, _levels(g.levels))
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        # a topic you can't edit (shared one, for a member) → your own "Practice Generator" topic instead
        tid = g.topic_id if g.topic_id and can_see(db, g.topic_id, uid_of(user)) and can_edit(db, g.topic_id, user) else None
        ids = save_generated(db, probs, tid, owner_id=owner_for(user))
        rows = [problem_row(db.one("SELECT p.*, t.title topic FROM problems p JOIN topics t ON t.id=p.topic_id WHERE p.id=?",
                                   (i,))) for i in ids]
        return {"problem_ids": ids, "topic_id": rows[0]["topic_id"] if rows else None, "problems": rows}

    # ------------------------------------------------------------ exam simulation
    @app.post("/api/exams")
    def exam_start(e: ExamStartIn, user: dict = Depends(current_user)):
        import random as _r
        sql = ("SELECT p.*, t.title topic, t.pool_key, c.name course FROM problems p JOIN topics t ON t.id=p.topic_id "
               "JOIN courses c ON c.id=t.course_id WHERE (" + vis("t", uid_of(user)))
        args: list = []
        if e.topic_ids:
            sql += f" AND p.topic_id IN ({','.join('?' * len(e.topic_ids))})"
            args += e.topic_ids
            extra = sorted({i for tid in e.topic_ids if can_see(db, tid, uid_of(user)) for i in pool_topic_ids(db, tid)})
            if extra:  # shared pool questions on the same topics
                sql += f" OR p.topic_id IN ({','.join('?' * len(extra))})"
                args += extra
        sql += ")"
        if e.courses:
            sql += f" AND c.name IN ({','.join('?' * len(e.courses))})"
            args += e.courses
        pool = [problem_row(r) for r in db.q(sql, args)]
        pool = [p for p in pool if p["answer_value"] is not None]
        levels = _levels(e.levels)
        if levels:
            pool = [p for p in pool if (p.get("level") or "intermediate") in levels]
        e.fresh = max(0, min(e.fresh, 40))  # members may call this: keep the shared DB from being flooded
        if e.fresh:
            from core.generators import GENERATORS
            gen_courses = {c for c, _, _ in GENERATORS.values()}
            courses = [c for c in (e.courses or sorted({p["course"] for p in pool})) if c in gen_courses]
            if not courses:
                courses = [None] if not e.courses else []
            fresh = []
            for i in range(e.fresh if courses else 0):
                try:
                    fresh += gen_generate(course=courses[i % len(courses)], count=1, levels=levels)
                except ValueError:  # no generator at this level for that course
                    pass
            ids = save_generated(db, fresh, owner_id=owner_for(user))
            pool += [problem_row(db.one("SELECT p.*, t.title topic, c.name course FROM problems p JOIN topics t "
                                        "ON t.id=p.topic_id JOIN courses c ON c.id=t.course_id WHERE p.id=?", (i,)))
                     for i in ids]
        if not pool:
            raise HTTPException(400, "Seçime uygun sayısal soru yok. Önce soru üret veya başka konu seç.")
        _r.shuffle(pool)
        if e.spread:  # round-robin over topics so one big topic can't fill the whole exam
            by: dict[str, list] = {}
            for p in pool:
                by.setdefault(p["topic"], []).append(p)
            groups, pool = list(by.values()), []
            _r.shuffle(groups)
            while any(groups):
                pool += [g.pop() for g in groups if g]
        chosen = pool[:max(1, min(e.count, 40))]
        title = e.title or "Exam – " + ", ".join(sorted({p["course"] for p in chosen}))
        with db.tx() as c:
            exam_id = c.execute("INSERT INTO exams(title, minutes, problem_ids, total, user_id) VALUES (?,?,?,?,?)",
                                (title, e.minutes, json.dumps([p["id"] for p in chosen]), len(chosen),
                                 user["id"])).lastrowid
        questions = [{"id": p["id"], "title": p["title"], "question": p["question"], "given": p["given"],
                      "level": p.get("level"), "pool_key": p.get("pool_key"),
                      "course": p["course"], "topic": p["topic"], "ask": p["answer_prompt"], "unit": p["answer_unit"],
                      "angle_mode": p["angle_mode"]} for p in chosen]
        return {"id": exam_id, "title": title, "minutes": e.minutes, "questions": questions}

    @app.post("/api/exams/{exam_id}/submit")
    def exam_submit(exam_id: int, s: ExamSubmitIn, user: dict = Depends(current_user)):
        ex = db.one("SELECT * FROM exams WHERE id=? AND user_id=?", (exam_id, user["id"]))
        if not ex:
            raise HTTPException(404, "Sınav bulunamadı")
        results = []
        for pid in json.loads(ex["problem_ids"]):
            row = db.one("SELECT p.*, t.title topic FROM problems p JOIN topics t ON t.id=p.topic_id WHERE p.id=?", (pid,))
            if not row:
                continue
            p = problem_row(row)
            given = s.answers.get(str(pid), "")
            results.append({"id": pid, "title": p["title"], "question": p["question"], "your_answer": given,
                            "correct_value": p["answer_value"], "unit": p["answer_unit"], "answer": p["answer"],
                            "ok": grade_answer(given, p["answer_value"]), "steps": p["steps"]})
        score = sum(r["ok"] for r in results)
        with db.tx() as c:
            c.execute("UPDATE exams SET finished_at=?, score=?, detail_json=? WHERE id=?",
                      (datetime.now().isoformat(timespec="seconds"), score,
                       json.dumps([{k: r[k] for k in ("id", "your_answer", "ok")} for r in results]), exam_id))
        return {"id": exam_id, "score": score, "total": len(results),
                "percent": round(100 * score / max(1, len(results))), "results": results}

    @app.get("/api/exams")
    def exam_history(user: dict = Depends(current_user)):
        return db.q("SELECT id, title, created_at, finished_at, score, total, minutes FROM exams "
                    "WHERE finished_at IS NOT NULL AND user_id=? ORDER BY id DESC LIMIT 30", (user["id"],))

    @app.get("/api/casio")
    def casio(expr: str, angle: str = "Deg"):
        try:
            r = convert(expr, angle)
        except CasioError as e:
            raise HTTPException(422, str(e)) from e
        r.pop("value", None)
        return r

    # ------------------------------------------------------------ export
    @app.post("/api/export")
    def export(e: ExportIn, user: dict = Depends(current_user)):
        from exporter import export_topics_pdf
        topics = []
        for tid in e.topic_ids:
            t = topic_detail(db, tid, uid_of(user))
            if t:
                t["problems"] = problems(tid, False, user)
                topics.append(t)
        if not topics:
            raise HTTPException(400, "En az bir konu seçin")
        slug = re.sub(r"[^\w]+", "-", "-".join(t["title"] for t in topics))[:60].strip("-")
        if WEB:  # free hosts have little disk: drop exports older than an hour
            for old in config.export_dir().glob("*.pdf"):
                if old.stat().st_mtime < datetime.now().timestamp() - 3600:
                    old.unlink(missing_ok=True)
        out = config.export_dir() / f"StudyForge-{slug}-{e.page}-{datetime.now():%Y%m%d-%H%M%S}.pdf"
        export_topics_pdf(topics, out, e.page, e.title, e.include_problems)
        return {"path": str(out), "name": out.name, "url": f"/api/exports/{out.name}"}

    @app.get("/api/exports/{name}")
    def get_export(name: str):
        p = (config.export_dir() / Path(name).name)
        if not p.exists():
            raise HTTPException(404)
        return FileResponse(p, media_type="application/pdf", filename=p.name)

    @app.post("/api/reveal")
    def reveal(payload: dict[str, str] = Body(...)):
        """Open an exported file with the default app (Preview) on macOS."""
        p = Path(payload.get("path", ""))
        if not p.exists() or config.export_dir() not in p.resolve().parents:
            raise HTTPException(400, "Geçersiz yol")
        if sys.platform == "darwin":
            subprocess.Popen(["open", "-R", str(p)] if payload.get("reveal") else ["open", str(p)])
            return {"ok": True}
        return {"ok": False}

    # ------------------------------------------------------------ static UI
    if WEB:  # online: serve our own scripts minified (vendor files are already minified)
        _min_cache: dict[str, bytes] = {}

        @app.get("/static/{name}.js")
        def minified_js(name: str):
            if not re.fullmatch(r"[a-z]+", name):
                raise HTTPException(404)
            if name not in _min_cache:
                src = config.STATIC_DIR / f"{name}.js"
                if not src.is_file():
                    raise HTTPException(404)
                text = src.read_text(encoding="utf-8")
                try:
                    import rjsmin
                    text = rjsmin.jsmin(text)
                except Exception:  # noqa: BLE001 - fall back to the original file
                    pass
                _min_cache[name] = ("/* StudyForge · created by cont (contraakarm) */\n" + text).encode("utf-8")
            return RawResponse(_min_cache[name], media_type="application/javascript",
                               headers={"Cache-Control": "no-cache"})

    app.mount("/static", StaticFiles(directory=str(config.STATIC_DIR)), name="static")

    @app.get("/")
    def index():
        return RedirectResponse("/static/index.html")

    return app
