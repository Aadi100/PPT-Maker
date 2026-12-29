"""Radixyn Slides web app and API.

Run:  uvicorn app.main:app --host 127.0.0.1 --port 8080
Web page at /, API under /api (cookie login) and /api/v1 (X-API-Key header, Pro and Business plans).
"""
from __future__ import annotations

import threading
import time
import shutil
import uuid
from collections import defaultdict, deque
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, File, Header, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import brandlogo
from . import __version__
from . import images as img_mod
from . import videos as vid_mod
from .accounts import COOKIE, GUEST_COOKIE, Accounts, AuthError, LimitError
from .billing import Billing, BillingError
from .config import ROOT, Settings, load_settings
from .db import DB, now
from .designer import normalize
from .export import ExportError, pdf_to_pngs, pptx_to_pdf
from .generator import build_deck, insert_slide, make_outline, rewrite_slide, translate_deck
from .jobs import Jobs
from .llm import LLMError, get_provider
from .quality import report as quality_report
from .models import BrandKit, Deck, GenerateRequest, ImageRef, Language, Outline
from .render_pptx import render_pptx
from .sources import SourceError, extract
from .store import DeckStore
from .templates import public_list as templates_public_list
from . import themegen
from .themes import is_theme, list_themes, theme_info


class ThemeColors(BaseModel):
    primary: str
    accent: str = ""
    dark: bool = False
    font: str = "clean"
    style: str = "minimal"
    background: str = "solid"
    cards: str = "soft"


class Creds(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)


class KeyReq(BaseModel):
    name: str = ""


class GenBody(BaseModel):
    topic: str = Field(default="", max_length=2000)
    source_id: Optional[str] = None
    text: str = Field(default="", max_length=200_000)   # paste text directly instead of a file
    slides: int = Field(default=8, ge=3, le=40)
    language: Language = "en"
    tone: str = "professional"
    audience: str = Field(default="", max_length=200)
    theme: str = "radixyn"
    images: bool = True
    videos: bool = True
    detail: str = "normal"
    outline: Optional[Outline] = None
    template: str = Field(default="", max_length=40)


class RewriteBody(BaseModel):
    instruction: str = Field(min_length=2, max_length=500)


class ImageSearch(BaseModel):
    query: str = Field(min_length=2, max_length=80)


class PlanBody(BaseModel):
    email: str
    plan: str
    days: int = 31


class InsertBody(BaseModel):
    after: int = Field(ge=-1)
    request: str = Field(min_length=2, max_length=500)


class ShareBody(BaseModel):
    allow_download: bool = False


class TranslateBody(BaseModel):
    language: Language


class Ctx:
    """Everything the routes need, built once. Tests build their own with a temp data dir."""

    def __init__(self, settings: Settings):
        self.s = settings
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        self.db = DB(settings.mongodb_uri, settings.mongodb_name)
        self.acc = Accounts(self.db, settings)
        self.billing = Billing(self.acc, settings)
        self.store = DeckStore(settings.decks_dir)
        self.jobs = Jobs(self.db, settings.max_parallel_jobs)
        self.provider = get_provider(settings)
        self.images = img_mod.get_source(settings)
        self.videos = vid_mod.get_video_source(settings)
        self.sources_dir = settings.data_dir / "sources"
        self.sources_dir.mkdir(parents=True, exist_ok=True)
        self.rate: dict[str, deque] = defaultdict(deque)
        self.deck_locks: dict[str, threading.Lock] = defaultdict(threading.Lock)


def create_app(settings: Settings | None = None) -> FastAPI:
    ctx = Ctx(settings or load_settings())
    app = FastAPI(title="Radixyn Slides", version=__version__, docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.state.ctx = ctx

    # ---------------- errors ----------------
    for exc_t in (AuthError, LimitError, BillingError):
        @app.exception_handler(exc_t)
        async def _h(request: Request, exc: Exception):
            return JSONResponse({"error": str(exc)}, status_code=getattr(exc, "status", 400))

    @app.exception_handler(SourceError)
    async def _src(request: Request, exc: SourceError):
        return JSONResponse({"error": str(exc)}, status_code=400)

    @app.exception_handler(LLMError)
    async def _llm(request: Request, exc: LLMError):
        return JSONResponse({"error": "The AI service did not answer. Please try again in a minute."},
                            status_code=503)

    # ---------------- auth ----------------
    def client_ip(request: Request) -> str:
        fwd = request.headers.get("x-forwarded-for", "")
        return (fwd.split(",")[0].strip() if fwd else "") or (request.client.host if request.client else "?")

    def limit_rate(key: str, n: int, per_s: int) -> None:
        q = ctx.rate[key]
        t = time.time()
        while q and q[0] < t - per_s:
            q.popleft()
        if len(q) >= n:
            raise HTTPException(429, "Too many requests. Please slow down.")
        q.append(t)

    def current_user(request: Request, response: Response,
                     x_api_key: Optional[str] = Header(default=None),
                     authorization: Optional[str] = Header(default=None)) -> dict:
        bearer = authorization[7:].strip() if (authorization or "").lower().startswith("bearer ") else ""
        key = x_api_key or (bearer if bearer.startswith("rdx_") else "")
        if key:
            u = ctx.acc.from_api_key(key)
            if not ctx.acc.plan_of(u).api_access:
                raise LimitError("API access is part of the Pro and Max plans.", 403)
            request.state.via_key = True
            limit_rate("key:" + u["id"], 60, 60)
            return u
        request.state.via_key = False
        token = bearer or request.cookies.get(COOKIE, "")
        if token and (u := ctx.acc.from_token(token)):
            if not bearer and request.method not in ("GET", "HEAD") and request.headers.get("x-rs") != "1":
                raise HTTPException(403, "Missing X-RS header.")   # simple CSRF guard for cookie logins
            return u
        if request.method not in ("GET", "HEAD") and request.headers.get("x-rs") != "1":
            raise HTTPException(403, "Missing X-RS header.")
        u = ctx.acc.guest(request.cookies.get(GUEST_COOKIE))
        if not u:
            u = ctx.acc.create_guest()
            response.set_cookie(GUEST_COOKIE, u["id"], max_age=365 * 86400, httponly=True, samesite="lax",
                                secure=ctx.s.base_url.startswith("https"))
        return u

    def touch(deck_id: str) -> float:
        rev = now()
        ctx.db.update("decks", {"id": deck_id}, set={"updated_at": rev})
        return rev

    def owned_deck(deck_id: str, user: dict) -> dict:
        row = ctx.db.one("decks", {"id": deck_id})
        if not row or row["user_id"] != user["id"] or not ctx.store.exists(deck_id):
            raise HTTPException(404, "Deck not found.")
        return row

    def set_session(resp: Response, user: dict) -> None:
        resp.set_cookie(COOKIE, ctx.acc.make_token(user), max_age=30 * 86400, httponly=True, samesite="lax",
                        secure=ctx.s.base_url.startswith("https"), domain=ctx.s.cookie_domain or None)


    @app.post("/api/auth/signup")
    def signup(body: Creds, request: Request, response: Response):
        if not ctx.s.allow_signup:
            raise AuthError("Sign-ups are closed.", 403)
        if request.headers.get("x-rs") != "1":
            raise HTTPException(403, "Missing X-RS header.")
        limit_rate("signup:" + client_ip(request), 5, 3600)
        u = ctx.acc.signup(body.email, body.password, request.cookies.get(GUEST_COOKIE))
        set_session(response, u)
        response.delete_cookie(GUEST_COOKIE)
        return me_payload(u)

    @app.post("/api/auth/login")
    def login(body: Creds, request: Request, response: Response):
        if request.headers.get("x-rs") != "1":
            raise HTTPException(403, "Missing X-RS header.")
        limit_rate("login:" + client_ip(request), 10, 600)
        u = ctx.acc.login(body.email, body.password, request.cookies.get(GUEST_COOKIE))
        set_session(response, u)
        response.delete_cookie(GUEST_COOKIE)
        return me_payload(u)

    @app.post("/api/auth/logout")
    def logout(response: Response):
        response.delete_cookie(COOKIE, domain=ctx.s.cookie_domain or None)
        return {"ok": True}

    def me_payload(u: dict) -> dict:
        plan = ctx.acc.plan_of(u)
        return {"id": u["id"], "uid": u.get("uid"), "email": u.get("email"), "guest": bool(u.get("is_guest")),
                "plan": plan.name, "plan_until": u.get("plan_until"), "limits": plan.__dict__,
                "usage": ctx.acc.usage(u),
                "brand": (BrandKit.model_validate_json(u["brand_json"]).model_dump() if u.get("brand_json") else None)}

    @app.get("/api/me")
    def me(user: dict = Depends(current_user)):
        return me_payload(user)

    # ---------------- API keys ----------------

    @app.post("/api/keys")
    def new_key(body: KeyReq, user: dict = Depends(current_user)):
        if user["is_guest"] or not ctx.acc.plan_of(user).api_access:
            raise LimitError("API access is part of the Pro and Max plans.", 403)
        if len(ctx.acc.list_keys(user)) >= 5:
            raise LimitError("You can have up to 5 API keys. Delete one first.", 400)
        return {"key": ctx.acc.create_key(user, body.name), "note": "Copy it now; it is not shown again."}

    @app.get("/api/keys")
    def keys(user: dict = Depends(current_user)):
        return [] if user["is_guest"] else ctx.acc.list_keys(user)

    @app.delete("/api/keys/{key_id}")
    def del_key(key_id: int, user: dict = Depends(current_user)):
        if user["is_guest"]:
            raise HTTPException(404)
        ctx.acc.revoke_key(user, key_id)
        return {"ok": True}

    # ---------------- sources (uploads) ----------------
    @app.post("/api/sources")
    async def upload_source(file: UploadFile = File(...), user: dict = Depends(current_user)):
        plan = ctx.acc.plan_of(user)
        data = await file.read(plan.max_upload_mb * 1024 * 1024 + 1)
        if len(data) > plan.max_upload_mb * 1024 * 1024:
            raise LimitError(f"Files up to {plan.max_upload_mb} MB on your plan.", 413)
        doc = extract(file.filename or "file", data, plan.max_source_pages)
        sid = uuid.uuid4().hex[:16]
        (ctx.sources_dir / f"{sid}.txt").write_text(doc.text, encoding="utf-8")
        ctx.db.insert("sources", {"id": sid, "user_id": user["id"], "filename": (file.filename or "")[:200],
                                  "chars": len(doc.text), "pages": doc.pages, "created_at": now()})
        return {"source_id": sid, "filename": file.filename, "pages": doc.pages, "chars": len(doc.text),
                "preview": doc.text[:400]}

    def source_text(sid: str | None, user: dict) -> str:
        if not sid:
            return ""
        row = ctx.db.one("sources", {"id": sid, "user_id": user["id"]})
        if not row:
            raise HTTPException(404, "Uploaded file not found. Please upload it again.")
        return (ctx.sources_dir / f"{sid}.txt").read_text(encoding="utf-8")

    # ---------------- generation ----------------

    def to_request(body: GenBody, user: dict) -> GenerateRequest:
        src = source_text(body.source_id, user) or body.text
        if not body.topic.strip() and not src.strip() and not body.outline:
            raise HTTPException(400, "Type a topic or upload a file.")
        if body.theme == "auto":
            body.theme = themegen.auto_pick(body.topic or (src[:300] if src else ""), body.audience, body.tone)
        if not is_theme(body.theme):
            body.theme = "radixyn"
        return GenerateRequest(topic=body.topic.strip(), source_text=src, slides=body.slides,
                               language=body.language, tone=body.tone if body.tone in
                               ("professional", "friendly", "academic", "persuasive", "simple") else "professional",
                               audience=body.audience, theme=body.theme, images=body.images,
                               videos=body.videos and body.images,
                               detail=body.detail if body.detail in ("brief", "normal", "detailed") else "normal",
                               outline=body.outline, template=body.template)

    @app.post("/api/outline")
    def outline(body: GenBody, request: Request, user: dict = Depends(current_user)):
        limit_rate("outline:" + user["id"], 20, 3600)
        req = to_request(body, user)
        plan = ctx.acc.plan_of(user)
        if req.slides > plan.max_slides:
            raise LimitError(f"Your plan allows up to {plan.max_slides} slides per deck.")
        ol, usage = make_outline(req, ctx.provider)
        ctx.acc.add_ai_cost(user, usage.calls, usage.cost_usd)
        return ol.model_dump()

    @app.post("/api/decks")
    def create_deck(body: GenBody, request: Request, user: dict = Depends(current_user)):
        req = to_request(body, user)
        if req.outline:
            req.slides = min(40, max(3, len(req.outline.slides)))
        ip = client_ip(request)
        plan = ctx.acc.check_deck_allowed(user, req.slides, ip)
        ctx.acc.count_deck(user, ip)
        deck_id = uuid.uuid4().hex[:12]
        brand = BrandKit.model_validate_json(user["brand_json"]) if (plan.brand_kit and user.get("brand_json")) \
            else None
        t = now()
        ctx.db.insert("decks", {"id": deck_id, "user_id": user["id"], "title": (req.topic or "New deck")[:200],
                                "status": "working", "slides": 0, "language": req.language, "theme": req.theme,
                                "created_at": t, "updated_at": t})
        ddir = ctx.store.dir(deck_id)
        ddir.mkdir(parents=True, exist_ok=True)

        def work(progress):
            try:
                deck, usage = build_deck(req, ctx.provider, ctx.images if plan.images else img_mod.ImageSource(),
                                         ddir, progress, deck_id, video_source=ctx.videos,
                                         max_videos=(1 if plan.watermark else ctx.s.max_videos) if plan.images else 0)
            except Exception:
                ctx.db.update("decks", {"id": deck_id}, set={"status": "failed"})
                # a failed deck doesn't use up the month's allowance
                ctx.acc.uncount_deck(user)
                raise
            deck.watermark = plan.watermark
            deck.brand = brand_for_deck(brand, user, ddir)
            ctx.store.save(deck)
            ctx.store.checkpoint(deck_id, "first_draft")
            ctx.acc.add_ai_cost(user, usage.calls, usage.cost_usd)
            progress("Building the PowerPoint file", 0.88)
            render_pptx(deck, ddir, ctx.s.cache_dir, ddir / "deck.pptx")
            from . import __version__ as _v
            (ddir / "built-with.txt").write_text(_v, encoding="utf-8")
            progress("Drawing slide previews", 0.94)
            draw_previews(deck_id)
            ctx.db.update("decks", {"id": deck_id}, set={"title": deck.title[:200], "status": "ready",
                                                         "slides": len(deck.slides), "updated_at": now()})

        jid = ctx.jobs.submit(user["id"], "deck", work, deck_id)
        return {"job_id": jid, "deck_id": deck_id}

    @app.get("/api/jobs/{job_id}")
    def job(job_id: str, user: dict = Depends(current_user)):
        j = ctx.jobs.get(job_id)
        if not j or j["user_id"] != user["id"]:
            raise HTTPException(404, "Job not found.")
        out = {k: j[k] for k in ("id", "deck_id", "status", "progress", "message", "error")}
        if j["status"] == "done" and j["deck_id"]:
            out["pptx_url"] = f"/api/decks/{j['deck_id']}/export.pptx"
            out["pdf_url"] = f"/api/decks/{j['deck_id']}/export.pdf"
        return out

    # ---------------- decks ----------------
    @app.get("/api/decks")
    def list_decks(user: dict = Depends(current_user)):
        return ctx.db.all("decks", {"user_id": user["id"], "status": {"$ne": "failed"}}, sort=[("updated_at", -1)],
                          limit=100, fields=["id", "title", "status", "slides", "language", "theme", "created_at",
                                             "updated_at"])

    @app.get("/api/decks/{deck_id}")
    def get_deck(deck_id: str, user: dict = Depends(current_user)):
        row = owned_deck(deck_id, user)
        return ctx.store.load(deck_id).model_dump() | {"rev": row["updated_at"]}

    @app.put("/api/decks/{deck_id}")
    def save_deck(deck_id: str, deck: Deck, user: dict = Depends(current_user)):
        owned_deck(deck_id, user)
        old = ctx.store.load(deck_id)
        plan = ctx.acc.plan_of(user)
        if len(deck.slides) > plan.max_slides + 2:
            raise LimitError(f"Your plan allows up to {plan.max_slides} slides per deck.")
        deck.id = deck_id
        deck.watermark = plan.watermark
        deck.brand = old.brand if plan.brand_kit else None
        if not is_theme(deck.theme):
            deck.theme = old.theme
        ddir = ctx.store.dir(deck_id)
        for s in deck.slides:   # only allow images that already belong to this deck
            if s.image and s.image.path and not (ddir / Path(s.image.path).name).exists():
                s.image = None
            elif s.image:
                s.image.path = Path(s.image.path).name
            if s.video and not (s.video.path and s.video.poster and (ddir / Path(s.video.path).name).exists()
                    and (ddir / Path(s.video.poster).name).exists()):
                s.video = None
            elif s.video:
                s.video.path, s.video.poster = Path(s.video.path).name, Path(s.video.poster).name
        deck = normalize(deck, images=True, edit=True)
        ctx.store.checkpoint(deck_id, "edit", min_gap=600)
        ctx.store.save(deck)
        rev = now()
        ctx.db.update("decks", {"id": deck_id}, set={"title": deck.title[:200], "slides": len(deck.slides),
                                                     "theme": deck.theme, "updated_at": rev})
        return deck.model_dump() | {"rev": rev}

    @app.get("/api/decks/{deck_id}/versions")
    def deck_versions(deck_id: str, user: dict = Depends(current_user)):
        owned_deck(deck_id, user)
        return {"versions": ctx.store.versions(deck_id)}

    @app.post("/api/decks/{deck_id}/versions/{version_id}/restore")
    def restore_version(deck_id: str, version_id: str, user: dict = Depends(current_user)):
        owned_deck(deck_id, user)
        with ctx.deck_locks[deck_id]:
            try:
                old = ctx.store.load_version(deck_id, version_id)
            except (ValueError, FileNotFoundError):
                raise HTTPException(404, "That version isn't available any more.") from None
            cur = ctx.store.load(deck_id)
            plan = ctx.acc.plan_of(user)
            old.id, old.watermark = deck_id, plan.watermark
            old.brand = cur.brand if plan.brand_kit else None
            ddir = ctx.store.dir(deck_id)
            for sl in old.slides:      # a picture file that is gone can't come back
                if sl.image and sl.image.path and not (ddir / Path(sl.image.path).name).exists():
                    sl.image = None
                if sl.video and not (sl.video.path and sl.video.poster and (ddir / Path(sl.video.path).name).exists()
                        and (ddir / Path(sl.video.poster).name).exists()):
                    sl.video = None
                elif sl.video:
                    sl.video.path, sl.video.poster = Path(sl.video.path).name, Path(sl.video.poster).name
            ctx.store.checkpoint(deck_id, "before_restore")
            ctx.store.save(old)
        rev = now()
        ctx.db.update("decks", {"id": deck_id}, set={"title": old.title[:200], "slides": len(old.slides),
                                                     "theme": old.theme, "updated_at": rev})
        return old.model_dump() | {"rev": rev}

    @app.delete("/api/decks/{deck_id}")
    def delete_deck(deck_id: str, user: dict = Depends(current_user)):
        owned_deck(deck_id, user)
        ctx.store.delete(deck_id)
        ctx.db.delete("decks", {"id": deck_id})
        ctx.db.update("shares", {"deck_id": deck_id}, set={"revoked": 1}, many=True)
        return {"ok": True}


    @app.post("/api/decks/{deck_id}/slides/{index}/rewrite")
    def rewrite(deck_id: str, index: int, body: RewriteBody, user: dict = Depends(current_user)):
        owned_deck(deck_id, user)
        limit_rate("rewrite:" + user["id"], 40, 3600)
        deck = ctx.store.load(deck_id)
        if not 0 <= index < len(deck.slides):
            raise HTTPException(404, "No such slide.")
        new, usage = rewrite_slide(deck, index, body.instruction, ctx.provider)
        ctx.acc.add_ai_cost(user, usage.calls, usage.cost_usd)
        ctx.store.checkpoint(deck_id, "ai_rewrite")
        deck.slides[index] = new
        ctx.store.save(deck)
        return new.model_dump() | {"rev": touch(deck_id)}


    @app.post("/api/decks/{deck_id}/slides/insert")
    def insert(deck_id: str, body: InsertBody, user: dict = Depends(current_user)):
        owned_deck(deck_id, user)
        limit_rate("rewrite:" + user["id"], 40, 3600)
        deck = ctx.store.load(deck_id)
        plan = ctx.acc.plan_of(user)
        if len(deck.slides) >= plan.max_slides + 2:
            raise LimitError(f"Your plan allows up to {plan.max_slides} slides per deck.")
        after = min(body.after, len(deck.slides) - 1)
        new, usage = insert_slide(deck, after, body.request, ctx.provider)
        ctx.acc.add_ai_cost(user, usage.calls, usage.cost_usd)
        ctx.store.checkpoint(deck_id, "ai_insert")
        deck.slides.insert(after + 1, new)
        ctx.store.save(deck)
        ctx.db.update("decks", {"id": deck_id}, set={"slides": len(deck.slides)})
        return {"index": after + 1, "slide": new.model_dump(), "rev": touch(deck_id)}

    @app.get("/api/decks/{deck_id}/quality")
    def quality(deck_id: str, user: dict = Depends(current_user)):
        owned_deck(deck_id, user)
        return quality_report(ctx.store.load(deck_id), ctx.store.dir(deck_id), ctx.s.cache_dir)

    @app.post("/api/decks/{deck_id}/translate")
    def translate(deck_id: str, body: TranslateBody, request: Request, user: dict = Depends(current_user)):
        """Makes a translated copy (counts as one deck). Pictures and numbers are kept."""
        row = owned_deck(deck_id, user)
        src = ctx.store.load(deck_id)
        if src.language == body.language:
            raise HTTPException(400, "The deck is already in that language.")
        ip = client_ip(request)
        ctx.acc.check_deck_allowed(user, min(len(src.slides), ctx.acc.plan_of(user).max_slides), ip)
        ctx.acc.count_deck(user, ip)
        new_id = uuid.uuid4().hex[:12]
        t = now()
        ctx.db.insert("decks", {"id": new_id, "user_id": user["id"], "title": row["title"], "status": "working",
                                "slides": 0, "language": body.language, "theme": src.theme, "created_at": t,
                                "updated_at": t})
        ndir = ctx.store.dir(new_id)
        ndir.mkdir(parents=True, exist_ok=True)

        def work(progress):
            import shutil as _sh
            try:
                deck, usage = translate_deck(src, body.language, ctx.provider, progress)
            except Exception:
                ctx.db.update("decks", {"id": new_id}, set={"status": "failed"})
                ctx.acc.uncount_deck(user)
                raise
            for sl in deck.slides:
                if sl.image and sl.image.path:
                    p = ctx.store.dir(deck_id) / sl.image.path
                    if p.exists():
                        _sh.copy(p, ndir / sl.image.path)
                if sl.video:
                    for name in (sl.video.path, sl.video.poster):
                        p = ctx.store.dir(deck_id) / Path(name).name
                        if name and p.exists():
                            _sh.copy(p, ndir / p.name)
            if deck.brand and deck.brand.logo_path and (ctx.store.dir(deck_id) / brandlogo.DECK_NAME).exists():
                _sh.copy(ctx.store.dir(deck_id) / brandlogo.DECK_NAME, ndir / brandlogo.DECK_NAME)
            deck.id = new_id
            ctx.store.save(deck)
            ctx.store.checkpoint(new_id, "first_draft")
            ctx.acc.add_ai_cost(user, usage.calls, usage.cost_usd)
            render_pptx(deck, ndir, ctx.s.cache_dir, ndir / "deck.pptx")
            from . import __version__ as _v
            (ndir / "built-with.txt").write_text(_v, encoding="utf-8")
            draw_previews(new_id)
            ctx.db.update("decks", {"id": new_id}, set={"title": deck.title[:200], "status": "ready",
                                                        "slides": len(deck.slides), "updated_at": now()})

        return {"job_id": ctx.jobs.submit(user["id"], "translate", work, new_id), "deck_id": new_id}

    @app.post("/api/decks/{deck_id}/slides/{index}/image/search")
    def image_search(deck_id: str, index: int, body: ImageSearch, user: dict = Depends(current_user)):
        owned_deck(deck_id, user)
        limit_rate("img:" + user["id"], 30, 3600)
        deck = ctx.store.load(deck_id)
        if not 0 <= index < len(deck.slides):
            raise HTTPException(404, "No such slide.")
        s = deck.slides[index]
        aspect = 13.333 / 7.5 if s.layout == "image_full" else 0.42 * 13.333 / 7.5
        used = {sl.image.url for sl in deck.slides if sl.image}
        ref = img_mod.fetch_for(body.query, ctx.images, ctx.store.dir(deck_id), aspect, used)
        if not ref:
            raise HTTPException(404, "No free-to-use photo found for that search. Try other words.")
        ctx.store.checkpoint(deck_id, "picture", min_gap=120)
        s.image, s.image_query = ref, body.query
        if s.layout not in ("bullets_image", "image_full", "title"):
            s.layout = "bullets_image"
        ctx.store.save(deck)
        return s.model_dump() | {"rev": touch(deck_id)}

    @app.post("/api/decks/{deck_id}/slides/{index}/image")
    async def image_upload(deck_id: str, index: int, file: UploadFile = File(...),
                           user: dict = Depends(current_user)):
        owned_deck(deck_id, user)
        deck = ctx.store.load(deck_id)
        if not 0 <= index < len(deck.slides):
            raise HTTPException(404, "No such slide.")
        data = await file.read(10 * 1024 * 1024 + 1)
        if len(data) > 10 * 1024 * 1024:
            raise LimitError("Images up to 10 MB.", 413)
        s = deck.slides[index]
        aspect = 13.333 / 7.5 if s.layout == "image_full" else 0.42 * 13.333 / 7.5
        name = uuid.uuid4().hex[:16] + ".jpg"
        if not img_mod.fit_image(data, ctx.store.dir(deck_id) / name, aspect):
            raise HTTPException(400, "That image could not be used. Use a JPG or PNG at least 500 px wide.")
        ctx.store.checkpoint(deck_id, "picture", min_gap=120)
        s.image = ImageRef(path=name, license="Uploaded", title=(file.filename or "")[:100])
        if s.layout not in ("bullets_image", "image_full", "title"):
            s.layout = "bullets_image"
        ctx.store.save(deck)
        return s.model_dump() | {"rev": touch(deck_id)}

    @app.post("/api/decks/{deck_id}/slides/{index}/video/search")
    def video_search(deck_id: str, index: int, body: ImageSearch, user: dict = Depends(current_user)):
        owned_deck(deck_id, user)
        if ctx.videos.name == "none":
            raise HTTPException(400, "Video clips need a free Pexels or Pixabay key in the server settings.")
        limit_rate("vid:" + user["id"], 15, 3600)
        deck = ctx.store.load(deck_id)
        if not 0 <= index < len(deck.slides):
            raise HTTPException(404, "No such slide.")
        s = deck.slides[index]
        if s.layout not in ("bullets_image", "image_full"):
            s.layout = "bullets_image"
        aspect = 13.333 / 7.5 if s.layout == "image_full" else 0.42 * 13.333 / 7.5
        used = {sl.video.url for sl in deck.slides if sl.video}
        ref = vid_mod.fetch_video(body.query, ctx.videos, ctx.store.dir(deck_id), aspect, used)
        if not ref:
            raise HTTPException(404, "No free-to-use video clip found for that search. Try other words.")
        ctx.store.checkpoint(deck_id, "video", min_gap=120)
        s.video, s.image_query = ref, body.query
        ctx.store.save(deck)
        return s.model_dump() | {"rev": touch(deck_id)}

    @app.delete("/api/decks/{deck_id}/slides/{index}/video")
    def video_remove(deck_id: str, index: int, user: dict = Depends(current_user)):
        owned_deck(deck_id, user)
        deck = ctx.store.load(deck_id)
        if not 0 <= index < len(deck.slides):
            raise HTTPException(404, "No such slide.")
        ctx.store.checkpoint(deck_id, "video", min_gap=120)
        deck.slides[index].video = None
        ctx.store.save(deck)
        return deck.slides[index].model_dump() | {"rev": touch(deck_id)}

    @app.get("/api/decks/{deck_id}/videos/{name}")
    def deck_video(deck_id: str, name: str, user: dict = Depends(current_user)):
        owned_deck(deck_id, user)
        p = ctx.store.dir(deck_id) / Path(name).name
        if not p.exists() or p.suffix.lower() != ".mp4":
            raise HTTPException(404, "Not found")
        return FileResponse(p, media_type="video/mp4")

    @app.delete("/api/decks/{deck_id}/slides/{index}/image")
    def image_remove(deck_id: str, index: int, user: dict = Depends(current_user)):
        owned_deck(deck_id, user)
        deck = ctx.store.load(deck_id)
        if not 0 <= index < len(deck.slides):
            raise HTTPException(404, "No such slide.")
        ctx.store.checkpoint(deck_id, "picture", min_gap=120)
        deck.slides[index].image = None
        deck.slides[index].video = None
        if deck.slides[index].layout in ("bullets_image", "image_full"):
            deck.slides[index].layout = "bullets"
        ctx.store.save(deck)
        return deck.slides[index].model_dump() | {"rev": touch(deck_id)}

    @app.get("/api/decks/{deck_id}/images/{name}")
    def deck_image(deck_id: str, name: str, user: dict = Depends(current_user)):
        owned_deck(deck_id, user)
        p = ctx.store.dir(deck_id) / Path(name).name
        if not p.exists() or p.suffix.lower() not in (".jpg", ".png"):
            raise HTTPException(404)
        return FileResponse(p)

    # ---------------- export ----------------
    def ensure_pptx(deck_id: str) -> Path:
        """The deck's .pptx, drawn again when it was made by an older version, so an update's new designs
        reach decks made before it (with their PDF and slide images)."""
        from . import __version__
        d = ctx.store.dir(deck_id)
        p = d / "deck.pptx"
        stamp = d / "built-with.txt"
        with ctx.deck_locks[deck_id]:
            old = stamp.read_text(encoding="utf-8").strip() if stamp.exists() else ""
            if p.exists() and old != __version__:
                import shutil as _sh
                for f in (p, d / "deck.pdf"):
                    f.unlink(missing_ok=True)
                _sh.rmtree(d / "preview", ignore_errors=True)
            if not p.exists():
                render_pptx(ctx.store.load(deck_id), d, ctx.s.cache_dir, p)
                stamp.write_text(__version__, encoding="utf-8")
        return p

    def safe_name(title: str) -> str:
        keep = "".join(c if c.isalnum() or c in " -_" else " " for c in title).strip()
        return ("-".join(keep.split())[:60] or "deck")

    @app.get("/api/decks/{deck_id}/export.pptx")
    def export_pptx(deck_id: str, user: dict = Depends(current_user)):
        row = owned_deck(deck_id, user)
        if row["status"] != "ready":
            raise HTTPException(409, "The deck is not ready yet.")
        return FileResponse(ensure_pptx(deck_id), filename=safe_name(row["title"]) + ".pptx",
                            media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation")

    def ensure_pdf(deck_id: str) -> Path:
        d = ctx.store.dir(deck_id)
        pdf = d / "deck.pdf"
        pptx = ensure_pptx(deck_id)
        with ctx.deck_locks[deck_id]:
            if not pdf.exists():
                try:
                    pptx_to_pdf(pptx, pdf, ctx.s.soffice_bin)
                except ExportError as e:
                    raise HTTPException(503, str(e))
        return pdf

    def png_response(path: Path, cache: str) -> Response:
        """Read the whole image first: a save can replace the preview folder while it is being sent."""
        try:
            data = path.read_bytes()
        except FileNotFoundError:
            raise HTTPException(404, "No such slide.")
        return Response(content=data, media_type="image/png", headers={"Cache-Control": cache})

    def draw_previews(deck_id: str) -> int:
        """Real slide images (from the PDF), so the editor shows exactly what the .pptx holds."""
        if not ctx.s.previews:
            return 0
        ddir = ctx.store.dir(deck_id)
        d = ddir / "preview"
        import shutil as _sh
        from . import __version__
        stamp = ddir / "built-with.txt"
        if (ddir / "deck.json").exists() and (not stamp.exists() or stamp.read_text(encoding="utf-8").strip() != __version__):
            try:
                ensure_pptx(deck_id)        # made by an older version: draw it again with today's designs
            except FileNotFoundError:
                return 0
        for _attempt in range(3):
            if d.exists() and any(d.glob("slide-*.png")):
                return len(list(d.glob("slide-*.png")))
            try:
                stamp = (ddir / "deck.json").stat().st_mtime_ns
                pdf = ensure_pdf(deck_id)
            except (HTTPException, FileNotFoundError):
                return 0
            with ctx.deck_locks[deck_id]:
                if d.exists() and any(d.glob("slide-*.png")):
                    return len(list(d.glob("slide-*.png")))
                tmp = ddir / f"preview-{uuid.uuid4().hex[:8]}"
                try:
                    n = len(pdf_to_pngs(pdf, tmp, 1280))
                except Exception:
                    n = 0
                try:
                    fresh = (ddir / "deck.json").stat().st_mtime_ns == stamp
                except FileNotFoundError:
                    fresh = False
                if n and fresh:
                    try:
                        _sh.rmtree(d, ignore_errors=True)
                        tmp.rename(d)     # swap in the whole set at once, so nobody reads half-written images
                        return n
                    except OSError:
                        pass
                _sh.rmtree(tmp, ignore_errors=True)   # the deck changed while drawing: draw again
        return 0

    @app.get("/api/decks/{deck_id}/export.pdf")
    def export_pdf(deck_id: str, user: dict = Depends(current_user)):
        row = owned_deck(deck_id, user)
        if row["status"] != "ready":
            raise HTTPException(409, "The deck is not ready yet.")
        if not ctx.acc.plan_of(user).pdf_export:
            raise LimitError("PDF export needs a paid plan.", 403)
        return FileResponse(ensure_pdf(deck_id), filename=safe_name(row["title"]) + ".pdf",
                            media_type="application/pdf")

    @app.get("/api/decks/{deck_id}/preview/{n}.png")
    def preview(deck_id: str, n: int, user: dict = Depends(current_user)):
        """Exact image of slide n (1-based), drawn from the real PDF. Cached until the deck changes."""
        owned_deck(deck_id, user)
        if not draw_previews(deck_id):
            raise HTTPException(503, "Previews need LibreOffice and poppler-utils on the server.")
        d = ctx.store.dir(deck_id) / "preview"
        for c in (d / f"slide-{n:02d}.png", d / f"slide-{n}.png", d / f"slide-{n:03d}.png"):
            if c.exists():
                return png_response(c, "private, max-age=86400")
        raise HTTPException(404, "No such slide.")

    # ---------------- share links (view in a browser, no account needed) ----------------
    def share_row(deck_id: str) -> dict | None:
        return ctx.db.one("shares", {"deck_id": deck_id, "revoked": 0}, sort=[("created_at", -1)])

    def share_out(row: dict | None) -> dict:
        if not row:
            return {"shared": False}
        return {"shared": True, "token": row["token"], "url": f"{ctx.s.base_url}/s/{row['token']}",
                "allow_download": bool(row["allow_download"]), "views": row["views"]}

    @app.get("/api/decks/{deck_id}/share")
    def share_status(deck_id: str, user: dict = Depends(current_user)):
        owned_deck(deck_id, user)
        return share_out(share_row(deck_id))

    @app.post("/api/decks/{deck_id}/share")
    def share_create(deck_id: str, body: ShareBody, user: dict = Depends(current_user)):
        row = owned_deck(deck_id, user)
        if row["status"] != "ready":
            raise HTTPException(409, "The deck is not ready yet.")
        existing = share_row(deck_id)
        if existing:
            ctx.db.update("shares", {"token": existing["token"]}, set={"allow_download": int(body.allow_download)})
        else:
            import secrets as _sec
            ctx.db.insert("shares", {"token": _sec.token_urlsafe(16), "deck_id": deck_id, "user_id": user["id"],
                                     "allow_download": int(body.allow_download), "views": 0, "revoked": 0,
                                     "created_at": now()})
        return share_out(share_row(deck_id))

    @app.delete("/api/decks/{deck_id}/share")
    def share_stop(deck_id: str, user: dict = Depends(current_user)):
        owned_deck(deck_id, user)
        ctx.db.update("shares", {"deck_id": deck_id}, set={"revoked": 1}, many=True)
        return {"shared": False}

    def public_share(token: str) -> tuple[dict, dict]:
        sh = ctx.db.one("shares", {"token": token, "revoked": 0})
        deck = ctx.db.one("decks", {"id": sh["deck_id"]}) if sh else None
        if not sh or not deck or deck["status"] != "ready" or not ctx.store.exists(deck["id"]):
            raise HTTPException(404, "This link doesn't work any more. Ask the owner for a new one.")
        return sh, deck

    @app.get("/api/share/{token}")
    def share_info(token: str, request: Request):
        sh, deck = public_share(token)
        limit_rate("view:" + client_ip(request), 120, 60)
        ctx.db.update("shares", {"token": token}, inc={"views": 1})
        d = ctx.store.load(deck["id"])
        return {"title": d.title, "slides": len(d.slides), "language": d.language, "rev": deck["updated_at"],
                "allow_download": bool(sh["allow_download"]), "notes": [s.notes for s in d.slides],
                "previews": ctx.s.previews}

    @app.get("/api/share/{token}/slide/{n}.png")
    def share_slide(token: str, n: int, request: Request):
        sh, deck = public_share(token)
        limit_rate("viewimg:" + client_ip(request), 600, 60)
        if not draw_previews(deck["id"]):
            raise HTTPException(503, "Slide images are not available on this server.")
        d = ctx.store.dir(deck["id"]) / "preview"
        for c in (d / f"slide-{n:02d}.png", d / f"slide-{n}.png", d / f"slide-{n:03d}.png"):
            if c.exists():
                return png_response(c, "public, max-age=3600")
        raise HTTPException(404, "No such slide.")

    @app.get("/api/share/{token}/download.pptx")
    def share_download(token: str):
        sh, deck = public_share(token)
        if not sh["allow_download"]:
            raise HTTPException(403, "The owner hasn't allowed downloads.")
        return FileResponse(ensure_pptx(deck["id"]), filename=safe_name(deck["title"]) + ".pptx",
                            media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation")

    @app.get("/s/{token}")
    def share_page(token: str):
        return FileResponse(ROOT / "web" / "view.html", media_type="text/html")

    # ---------------- brand kit ----------------
    @app.put("/api/brand")
    def set_brand(brand: BrandKit, user: dict = Depends(current_user)):
        if not ctx.acc.plan_of(user).brand_kit:
            raise LimitError("Brand colours and logo need the Pro plan.", 403)
        for c in (brand.primary, brand.accent):
            if c and not (len(c.lstrip("#")) == 6 and all(x in "0123456789abcdefABCDEF" for x in c.lstrip("#"))):
                raise HTTPException(400, "Colours must look like #1F6FEB.")
        old = BrandKit.model_validate_json(user["brand_json"]) if user.get("brand_json") else BrandKit()
        brand.logo_path, brand.logo_dark = old.logo_path, old.logo_dark
        ctx.acc.save_brand(user, brand.model_dump_json())
        return brand.model_dump()

    def user_brand(user: dict) -> BrandKit:
        return BrandKit.model_validate_json(user["brand_json"]) if user.get("brand_json") else BrandKit()

    @app.post("/api/brand/logo")
    async def brand_logo_upload(file: UploadFile = File(...), user: dict = Depends(current_user)):
        if not ctx.acc.plan_of(user).brand_kit:
            raise LimitError("Brand colours and logo need the Pro plan.", 403)
        data = await file.read(brandlogo.MAX_BYTES + 1)
        try:
            png, dark = brandlogo.prepare(data)
        except ValueError as e:
            raise HTTPException(400, str(e)) from None
        dest = brandlogo.user_file(ctx.s.data_dir, user["id"])
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(".tmp")
        tmp.write_bytes(png)
        tmp.replace(dest)
        brand = user_brand(user)
        brand.logo_path, brand.logo_dark = dest.name, dark
        ctx.acc.save_brand(user, brand.model_dump_json())
        return brand.model_dump() | {"logo_url": "/api/brand/logo?v=" + uuid.uuid4().hex[:8]}

    @app.get("/api/brand/logo")
    def brand_logo_get(user: dict = Depends(current_user)):
        p = brandlogo.user_file(ctx.s.data_dir, user["id"])
        if not user_brand(user).logo_path or not p.exists():
            raise HTTPException(404, "No logo yet.")
        return Response(p.read_bytes(), media_type="image/png", headers={"Cache-Control": "private, max-age=60"})

    @app.delete("/api/brand/logo")
    def brand_logo_delete(user: dict = Depends(current_user)):
        p = brandlogo.user_file(ctx.s.data_dir, user["id"])
        p.unlink(missing_ok=True)
        brand = user_brand(user)
        brand.logo_path, brand.logo_dark = "", False
        ctx.acc.save_brand(user, brand.model_dump_json())
        return brand.model_dump()

    def brand_for_deck(brand: BrandKit | None, user: dict, ddir: Path) -> BrandKit | None:
        """The account's brand kit for a new deck, with the logo copied into the deck's folder."""
        if brand is None:
            return None
        b = brand.model_copy()
        src = brandlogo.user_file(ctx.s.data_dir, user["id"])
        if b.logo_path and src.exists():
            shutil.copy(src, ddir / brandlogo.DECK_NAME)
            b.logo_path = brandlogo.DECK_NAME
        else:
            b.logo_path = ""
        return b

    # ---------------- billing ----------------
    @app.get("/api/billing/config")
    def billing_config():
        return ctx.billing.config()

    @app.post("/api/billing/paddle/webhook")
    @app.post("/billing/paddle")
    async def paddle_webhook(request: Request):
        raw = await request.body()
        return ctx.billing.handle_paddle(raw, request.headers.get("paddle-signature", ""))

    @app.post("/billing/gumroad/{secret}")
    async def gumroad_ping(secret: str, request: Request):
        form = dict(await request.form())
        return ctx.billing.handle_gumroad(secret, form)

    @app.post("/api/admin/plan")
    def admin_plan(body: PlanBody, authorization: Optional[str] = Header(default=None)):
        if not ctx.s.admin_token or authorization != f"Bearer {ctx.s.admin_token}":
            raise HTTPException(401, "Admin token needed.")
        u = ctx.acc.by_email(body.email)
        if not u or body.plan not in ctx.s.plans:
            raise HTTPException(404, "No such user or plan.")
        ctx.acc.set_plan(u, body.plan, now() + body.days * 86400 if body.plan != "free" else None, "admin")
        return {"ok": True}

    @app.get("/api/admin/stats")
    def admin_stats(authorization: Optional[str] = Header(default=None)):
        if not ctx.s.admin_token or authorization != f"Bearer {ctx.s.admin_token}":
            raise HTTPException(401, "Admin token needed.")
        sh = ctx.acc.shared.db
        from .shared.accounts import period
        def grouped(coll, match, key, total=None):
            grp = {"_id": "$" + key, "n": {"$sum": 1}} if not total else {"_id": "$" + key, "total": {"$sum": "$" + total}}
            return list(sh.c(coll).aggregate([{"$match": match}, {"$group": grp}]))
        return {"accounts": sh.count("users"),
                "paid": [{"plan": r["_id"], "n": r["n"]} for r in grouped("users", {"plan": {"$ne": "free"}}, "plan")],
                "slides_this_month": [{"metric": r["_id"], "total": r["total"]} for r in
                                      grouped("usage", {"tool": "slides", "period": period()}, "metric", "amount")],
                "decks_total": ctx.db.count("decks", {"status": "ready"})}

    # ---------------- misc ----------------
    @app.get("/api/themes")
    def themes():
        return list_themes()

    gallery_cache: list[dict] = []

    @app.get("/api/themes/gallery")
    def theme_gallery(q: str = "", family: str = "", mode: str = "", style: str = "", font: str = "",
                      offset: int = 0, limit: int = 60, kind: str = "templates"):
        if kind == "templates":     # the designed templates, art ones first, each with a real preview
            items = list_themes()
            words = [w for w in q.lower().split() if w]
            if words:
                items = [t for t in items if all(w in (t["name"] + " " + " ".join(t["tags"]) + " " + t["art"]).lower()
                                                 for w in words)]
            if mode in ("light", "dark"):
                items = [t for t in items if t["dark"] == (mode == "dark")]
            return {"total": len(items), "items": items[offset:offset + max(1, min(limit, 120))],
                    "combinations": themegen.options()["combinations"]}
        if not gallery_cache:
            gallery_cache.extend(themegen.presets())
        items = gallery_cache
        words = [w for w in q.lower().split() if w]
        if words:
            d = themegen.describe(q, limit=60)
            hits = [t for t in gallery_cache
                    if all(w in (t["name"].lower() + " " + " ".join(t["tags"])) for w in words)]
            keys = {t["key"] for t in hits}
            items = hits + [t for t in d if t["key"] not in keys]
        if family:
            items = [t for t in items if t.get("family") == family]
        if mode in ("light", "dark"):
            items = [t for t in items if t["dark"] == (mode == "dark")]
        if style:
            items = [t for t in items if t.get("style") == style]
        if font:
            items = [t for t in items if t.get("font") == font]
        limit = max(1, min(limit, 120))
        return {"total": len(items), "items": items[offset:offset + limit],
                "combinations": themegen.options()["combinations"]}

    @app.get("/api/themes/options")
    def theme_options():
        return themegen.options()

    @app.get("/api/themes/info")
    def theme_lookup(key: str):
        if not is_theme(key):
            raise HTTPException(404, "Unknown theme")
        return theme_info(key)

    @app.post("/api/themes/custom")
    def theme_custom(body: ThemeColors):
        try:
            c = themegen.from_brand(body.primary, body.accent, body.dark)
        except ValueError as e:
            raise HTTPException(400, str(e))
        key = themegen.custom_key(c, body.font if body.font in themegen.FONT else "clean",
                                  body.style if body.style in themegen.STYLES else "minimal",
                                  body.background if body.background in themegen.BACKGROUNDS else "solid",
                                  body.cards if body.cards in themegen.CARDS else "soft")
        return theme_info(key)

    @app.post("/api/themes/from-image")
    async def theme_from_image(file: UploadFile = File(...), dark: bool = False):
        data = await file.read(8_000_001)
        if len(data) > 8_000_000:
            raise HTTPException(413, "Picture is over 8 MB.")
        try:
            cols = themegen.colors_from_image(data)
        except Exception:
            raise HTTPException(400, "That file isn't a picture I can read.")
        c = themegen.from_brand(cols[0], cols[1] if len(cols) > 1 else "", dark)
        info = theme_info(themegen.custom_key(c, "clean", "minimal", "solid", "soft"))
        info["picked"] = cols
        return info

    @app.get("/api/templates")
    def starter_templates():
        return templates_public_list()

    @app.get("/api/health")
    def health():
        return {"ok": True, "version": __version__, "ai": ctx.provider.name, "images": ctx.images.name,
                "videos": ctx.videos.name}

    # ---------------- public API v1 (X-API-Key) ----------------
    @app.post("/api/v1/generate")
    def v1_generate(body: GenBody, request: Request, user: dict = Depends(current_user)):
        """One call: topic or text in, job id out. Poll /api/v1/jobs/{id}, then download pptx_url / pdf_url."""
        return create_deck(body, request, user)

    app.add_api_route("/api/v1/jobs/{job_id}", job, methods=["GET"])
    app.add_api_route("/api/v1/decks/{deck_id}", get_deck, methods=["GET"])
    app.add_api_route("/api/v1/decks/{deck_id}/export.pptx", export_pptx, methods=["GET"])
    app.add_api_route("/api/v1/decks/{deck_id}/export.pdf", export_pdf, methods=["GET"])
    app.add_api_route("/api/v1/themes", themes, methods=["GET"])

    web = ROOT / "web"
    if web.exists():
        from . import __version__ as _ver
        _index = (web / "index.html").read_text(encoding="utf-8").replace("__V__", _ver)

        @app.get("/", include_in_schema=False)
        def index_page():
            # the page names its scripts and styles with the version, so a browser never mixes an old
            # script with a new page after an update
            return Response(_index, media_type="text/html", headers={"Cache-Control": "no-cache"})

        @app.middleware("http")
        async def revalidate_assets(request, call_next):
            resp = await call_next(request)
            if request.url.path.endswith((".js", ".css", ".html", ".svg")):
                resp.headers["Cache-Control"] = "no-cache"
            return resp

        app.mount("/", StaticFiles(directory=str(web), html=True), name="web")
    return app


app = create_app() if __name__ != "__main__" and not __import__("os").environ.get("RS_NO_AUTOAPP") else None
