"""
Help & support: conversations with the Chirp team, from any Chirp server.

ourchirp.com is the hub: it keeps every conversation (registry DB) and the
Global Admin support inbox. Every other server relays the same user-facing
calls to the hub server-to-server, so the app works the same everywhere
and a self-hosted site needs nothing set up. Only what the person types and
attaches is sent; logs are an optional attachment they read first.

User-facing (any server; public, rate-limited per IP):
  POST /api/v1/support                         one message (website forms: support, TestFlight, Nest waitlist)
  POST /api/v1/support/threads                 start a conversation (multipart: kind, message, email?, files)
  GET  /api/v1/support/threads/{id}?token=     read it
  POST /api/v1/support/threads/{id}/messages   answer (multipart: token, body, files)
  GET  /api/v1/support/threads/{id}/files/{f}?token=
  GET  /api/v1/support/diagnostics             site admin: a log summary to review and attach

Global admin (hub):
  GET    /api/v1/admin/support?status=&kind=&q=&origin=&offset=&limit=
  GET    /api/v1/admin/support/stats
  GET    /api/v1/admin/support/{id}
  POST   /api/v1/admin/support/{id}/reply      (multipart: body, files)
  PATCH  /api/v1/admin/support/{id}            {status: open|done|deleted} (or old {done})
  DELETE /api/v1/admin/support/{id}            deleted (soft); ?purge=1 removes it and its files
  GET    /api/v1/admin/support/{id}/files/{f}
"""
import json
import logging
import os
import re
import secrets
import shutil
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime
from html import escape
from typing import List, Optional
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

logger = logging.getLogger("chirp.support")
router = APIRouter(tags=["support"])

KINDS = {"question": "Question", "problem": "Problem", "feature": "Feature idea",
         "testflight": "TestFlight request", "nest": "Chirp Nest waitlist", "other": "Other"}
STATUSES = ("open", "done", "deleted")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
HUB = os.environ.get("CHIRP_SUPPORT_HUB", "https://ourchirp.com").rstrip("/")
HUB_HOSTS = {"ourchirp.com", "www.ourchirp.com"}
MAX_FILES, MAX_FILE_MB, MAX_THREAD_MB = 3, 10, 40
OK_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".heic", ".txt", ".log", ".json", ".csv", ".pdf", ".zip", ".wav", ".mp3", ".m4a", ".flac", ".yaml", ".yml"}
_recent = defaultdict(deque)

try:   # multi-site server (chirp-server-instances)
    from ..registry_db import RegistrySessionLocal
    from ..registry_models import Instance, SupportMessage, SupportReply
    MULTI = True
except ImportError:
    MULTI = False


def is_hub(request: Optional[Request] = None) -> bool:
    """This server keeps the conversations (ourchirp.com), rather than relaying them."""
    if not MULTI:
        return False
    if os.environ.get("CHIRP_IS_SUPPORT_HUB") == "1":
        return True
    try:
        from ..config import settings
        if (urlparse(settings.public_url or "").hostname or "") in HUB_HOSTS:
            return True
    except Exception:  # noqa: BLE001
        pass
    return bool(request and (request.url.hostname or "") in HUB_HOSTS)


def _client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() if fwd else "") or (request.client.host if request.client else "")


def _rate_limit(ip: str, bucket: str = "new", most: int = 5, window: int = 3600):
    now, q = time.time(), _recent[(bucket, ip)]
    while q and now - q[0] > window:
        q.popleft()
    if len(q) >= most:
        raise HTTPException(429, "Too many messages from this address. Try again in an hour.")
    q.append(now)


def _sender(request: Request):
    """(username, site name) for a signed-in sender, else (None, None)."""
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        return None, None
    from .auth import verify_token
    payload = verify_token(auth[7:].strip())
    if not payload:
        return None, None
    site = None
    try:
        if MULTI and payload.get("active_instance_id"):
            reg = RegistrySessionLocal()
            try:
                inst = reg.query(Instance).filter(Instance.id == payload["active_instance_id"]).first()
                site = inst.name if inst else None
            finally:
                reg.close()
        elif not MULTI:
            from ..database import SessionLocal
            from ..models import AppSettings
            with SessionLocal() as db:
                s = db.query(AppSettings).first()
                site = getattr(s, "location_name", None) if s else None
    except Exception:  # noqa: BLE001
        pass
    return payload.get("sub"), site


def _version() -> Optional[str]:
    try:
        from pathlib import Path
        return (Path(__file__).resolve().parents[2] / "VERSION").read_text().strip()
    except OSError:
        return None


def _this_server() -> Optional[str]:
    try:
        from ..config import settings
        if settings.public_url:
            return settings.public_url.rstrip("/")
        from ..database import SessionLocal
        from ..models import AppSettings
        with SessionLocal() as db:
            s = db.query(AppSettings).first()
            return (getattr(s, "server_url", None) or "").rstrip("/") or None
    except Exception:  # noqa: BLE001
        return None


# ── mail to the Chirp team, and to people who left an email ─────────────
def _email_team(subject: str, html: str, text: str) -> bool:
    if MULTI:
        from ..services.platform_mail import global_admin_emails, send_platform_email
        to = global_admin_emails()
        return bool(to) and send_platform_email(to, subject, "Chirp support", subject, html, text)
    from ..database import SessionLocal
    from ..services.email_service import _get_smtp_config, _send, _wrap_html
    with SessionLocal() as db:
        cfg = _get_smtp_config(db)
    if not cfg or not cfg.get("admin_email"):
        return False
    return _send(cfg, cfg["admin_email"], subject, _wrap_html("Chirp support", subject, html), text)


def _email_person(to: str, subject: str, body: str) -> None:
    try:
        from ..services.platform_mail import send_platform_email
        html = (f"<p style='white-space:pre-wrap'>{escape(body)}</p>"
                "<p style='color:#888'>Answer in the Chirp app under My Profile → Help &amp; Support, "
                "or at ourchirp.com/support.html.</p>")
        send_platform_email([to], subject, "Chirp support", subject, html,
                            body + "\n\nAnswer in the Chirp app under My Profile → Help & Support.\n")
    except Exception as e:  # noqa: BLE001
        logger.warning("Support reply email failed: %s", e)


def _notify_team(m, text: str, new: bool) -> None:
    facts = [("From", m.name or m.username or m.email), ("Email", m.email), ("Account", m.username),
             ("Site", m.site), ("Server", m.origin), ("Version", m.app_version), ("Page", m.page)]
    rows = "".join(f"<tr><td style='padding:3px 12px 3px 0;color:#888'>{k}</td><td>{escape(str(v))}</td></tr>"
                   for k, v in facts if v)
    subject = (f"Chirp {KINDS.get(m.kind, 'message').lower()}: " if new else "Chirp support reply: ") + \
        f"{text[:60]}{'…' if len(text) > 60 else ''}"
    html = f"<table>{rows}</table><p style='white-space:pre-wrap'>{escape(text)}</p>" \
        "<p>Answer in Global Admin → Support.</p>"
    try:
        _email_team(subject, html, "\n".join(f"{k}: {v}" for k, v in facts if v) + f"\n\n{text}\n")
    except Exception as e:  # noqa: BLE001
        logger.warning("Support email failed: %s", e)


# ── files ───────────────────────────────────────────────────────────────
def _files_dir(message_id: str) -> str:
    from ..config import settings
    d = os.path.join(settings.data_dir, "support_files", re.sub(r"[^\w-]", "", message_id))
    os.makedirs(d, exist_ok=True)
    return d


async def _save_files(message_id: str, files: List[UploadFile]) -> list:
    files = [f for f in (files or []) if f and f.filename]
    if len(files) > MAX_FILES:
        raise HTTPException(400, f"Attach up to {MAX_FILES} files.")
    d = _files_dir(message_id)
    used = sum(os.path.getsize(os.path.join(d, x)) for x in os.listdir(d))
    out = []
    for f in files:
        name = os.path.basename(f.filename)[:120]
        ext = os.path.splitext(name)[1].lower()
        if ext not in OK_EXT:
            raise HTTPException(400, f"{name}: attach pictures, text or log files, PDFs, audio or a zip.")
        data = await f.read(MAX_FILE_MB * 1024 * 1024 + 1)
        if len(data) > MAX_FILE_MB * 1024 * 1024:
            raise HTTPException(400, f"{name} is over {MAX_FILE_MB} MB.")
        used += len(data)
        if used > MAX_THREAD_MB * 1024 * 1024:
            raise HTTPException(400, f"A conversation can hold up to {MAX_THREAD_MB} MB of files.")
        fid = uuid.uuid4().hex[:12]
        safe = re.sub(r'[^\w.\- ]', '_', name)
        with open(os.path.join(d, f"{fid}__{safe}"), "wb") as fh:
            fh.write(data)
        out.append({"id": fid, "name": name, "size": len(data), "type": f.content_type or ""})
    return out


def _file_path(message_id: str, fid: str) -> Optional[str]:
    d = _files_dir(message_id)
    for x in os.listdir(d):
        if x.startswith(f"{re.sub(r'[^0-9a-f]', '', fid)}__"):
            return os.path.join(d, x)
    return None


# ── thread rendering ────────────────────────────────────────────────────
def _status(m) -> str:
    return m.status or ("done" if m.done else "open")


def _thread(reg, m, for_admin: bool = False) -> dict:
    replies = reg.query(SupportReply).filter(SupportReply.message_id == m.id).order_by(SupportReply.created_at).all()
    first = {"id": m.id, "author": "user", "author_name": m.name or m.username, "body": m.message,
             "created_at": m.created_at.isoformat() + "Z", "attachments": m.attachments or []}
    msgs = [first] + [{"id": r.id, "author": r.author, "author_name": r.author_name if (for_admin or r.author == "user") else "Chirp support",
                       "body": r.body, "created_at": r.created_at.isoformat() + "Z", "attachments": r.attachments or []}
                      for r in replies]
    out = {"id": m.id, "kind": m.kind, "status": _status(m), "created_at": m.created_at.isoformat() + "Z",
           "updated_at": (m.updated_at or m.created_at).isoformat() + "Z", "messages": msgs}
    if for_admin:
        out.update({k: getattr(m, k) for k in ("name", "email", "username", "site", "page", "origin", "app_version")})
        out["admin_unread"] = bool(m.admin_unread)
    return out


def _own(reg, thread_id: str, token: str):
    m = reg.query(SupportMessage).filter(SupportMessage.id == thread_id).first()
    if not m or not m.token or not token or not secrets.compare_digest(m.token, token) or _status(m) == "deleted":
        raise HTTPException(404, "Conversation not found")
    return m


def _clean_email(email: Optional[str]) -> Optional[str]:
    email = (email or "").strip()[:200] or None
    if email and not EMAIL_RE.match(email):
        raise HTTPException(400, "Enter a valid email address, or leave it blank.")
    return email


# ── relay (every server that isn't the hub) ─────────────────────────────
def _relay(method: str, path: str, *, data: dict = None, files: list = None, params: dict = None, raw: bool = False):
    url = f"{HUB}/api/v1/support{path}"
    try:
        r = httpx.request(method, url, data=data, files=files, params=params, timeout=60,
                          headers={"User-Agent": f"Chirp/{_version() or 'unknown'} support relay"})
    except httpx.HTTPError as e:
        raise HTTPException(502, f"Couldn't reach Chirp support ({urlparse(HUB).hostname}). Check this server's internet connection. ({str(e)[:80]})")
    if raw:
        if r.status_code >= 400:
            raise HTTPException(r.status_code, "File not found")
        return Response(r.content, media_type=r.headers.get("content-type", "application/octet-stream"),
                        headers={"Content-Disposition": r.headers.get("content-disposition", "attachment")})
    try:
        body = r.json()
    except ValueError:
        raise HTTPException(502, "Chirp support answered oddly. Try again later.")
    if r.status_code >= 400:
        raise HTTPException(r.status_code, body.get("detail") if isinstance(body, dict) else "Support error")
    return body


async def _relay_files(files: List[UploadFile]) -> list:
    out = []
    for f in (files or []):
        if f and f.filename:
            out.append(("files", (os.path.basename(f.filename), await f.read(MAX_FILE_MB * 1024 * 1024 + 1), f.content_type or "application/octet-stream")))
    return out


# ── one message (website forms) ─────────────────────────────────────────
class SupportIn(BaseModel):
    kind: str = "question"
    name: Optional[str] = None
    email: Optional[str] = None
    message: str
    page: Optional[str] = None
    website: Optional[str] = None      # honeypot


@router.post("", status_code=201)
def submit(body: SupportIn, request: Request):
    if body.website:
        return {"ok": True}
    ip = _client_ip(request)
    _rate_limit(ip)
    kind = body.kind if body.kind in KINDS else "other"
    message = (body.message or "").strip()
    if len(message) < 5:
        raise HTTPException(400, "Write a few words so we know how to help.")
    email = _clean_email(body.email)
    username, site = _sender(request)
    if kind == "testflight" and not email:
        raise HTTPException(400, "Add the email of your Apple Account so we can send the TestFlight invite.")
    if kind == "nest" and not email:
        raise HTTPException(400, "Add your email so we can reach you.")
    if not email and not username:
        raise HTTPException(400, "Add your email so we can reply.")
    if not is_hub(request):
        return _relay("POST", "/threads", data={"kind": kind, "message": message[:4000], "email": email or "",
                                                "name": (body.name or "")[:120], "page": (body.page or "")[:200],
                                                "origin": _this_server() or "", "app_version": _version() or ""})
    return _create(kind, message, email, (body.name or "").strip()[:120] or None, (body.page or "").strip()[:200] or None,
                   username, site, ip, "ourchirp.com", _version(), [])


def _create(kind, message, email, name, page, username, site, ip, origin, app_version, attachments, msg_id=None):
    reg = RegistrySessionLocal()
    try:
        m = SupportMessage(id=msg_id or str(uuid.uuid4()), kind=kind, name=name, email=email, username=username, site=site,
                           page=page, message=message[:8000], ip=ip, status="open", token=secrets.token_urlsafe(24),
                           origin=(origin or "")[:200] or None, app_version=(app_version or "")[:40] or None,
                           updated_at=datetime.utcnow(), last_from="user", admin_unread=True, attachments=attachments or None)
        reg.add(m)
        reg.commit()
        _notify_team(m, message, new=True)
        return {"ok": True, "id": m.id, "token": m.token, "status": "open"}
    finally:
        reg.close()


# ── conversations ───────────────────────────────────────────────────────
@router.post("/threads", status_code=201)
async def start_thread(request: Request, kind: str = Form("question"), message: str = Form(...),
                       email: str = Form(""), name: str = Form(""), page: str = Form(""),
                       origin: str = Form(""), app_version: str = Form(""), website: str = Form(""),
                       site_hint: str = Form(""),
                       files: List[UploadFile] = File(default=[])):
    if website:
        return {"ok": True}
    ip = _client_ip(request)
    _rate_limit(ip)
    kind = kind if kind in KINDS else "other"
    message = (message or "").strip()
    if len(message) < 5:
        raise HTTPException(400, "Write a few words so we know how to help.")
    email = _clean_email(email)
    username, site = _sender(request)
    if not is_hub(request):
        return _relay("POST", "/threads", files=await _relay_files(files),
                      data={"kind": kind, "message": message[:8000], "email": email or "", "name": name[:120],
                            "page": page[:200], "origin": _this_server() or "", "app_version": _version() or "",
                            **({"site_hint": site} if site else {})})
    msg_id = str(uuid.uuid4())
    attachments = await _save_files(msg_id, files)
    return _create(kind, message, email, name.strip()[:120] or None, page.strip()[:200] or None,
                   username, site or (site_hint.strip()[:120] or None), ip,
                   origin.strip() or "ourchirp.com", app_version.strip() or _version(), attachments, msg_id=msg_id)


@router.get("/threads/{thread_id}")
def read_thread(thread_id: str, token: str, request: Request):
    if not is_hub(request):
        return _relay("GET", f"/threads/{thread_id}", params={"token": token})
    reg = RegistrySessionLocal()
    try:
        return _thread(reg, _own(reg, thread_id, token))
    finally:
        reg.close()


@router.post("/threads/{thread_id}/messages", status_code=201)
async def answer(thread_id: str, request: Request, token: str = Form(...), body: str = Form(...),
                 files: List[UploadFile] = File(default=[])):
    _rate_limit(_client_ip(request), "reply", 30)
    body = (body or "").strip()
    if not body and not any(f.filename for f in files or []):
        raise HTTPException(400, "Write something first.")
    if not is_hub(request):
        return _relay("POST", f"/threads/{thread_id}/messages", data={"token": token, "body": body[:8000]},
                      files=await _relay_files(files))
    reg = RegistrySessionLocal()
    try:
        m = _own(reg, thread_id, token)
        att = await _save_files(m.id, files)
        reg.add(SupportReply(message_id=m.id, author="user", author_name=m.name or m.username, body=body[:8000] or "(files)",
                             attachments=att or None))
        m.status, m.updated_at, m.last_from, m.admin_unread = "open", datetime.utcnow(), "user", True
        reg.commit()
        _notify_team(m, body or "(files)", new=False)
        return _thread(reg, m)
    finally:
        reg.close()


@router.get("/threads/{thread_id}/files/{fid}")
def thread_file(thread_id: str, fid: str, token: str, request: Request):
    if not is_hub(request):
        return _relay("GET", f"/threads/{thread_id}/files/{fid}", params={"token": token}, raw=True)
    reg = RegistrySessionLocal()
    try:
        _own(reg, thread_id, token)
    finally:
        reg.close()
    p = _file_path(thread_id, fid)
    if not p:
        raise HTTPException(404, "File not found")
    return FileResponse(p, filename=p.split("__", 1)[1])


# ── a log summary to attach (site admins; they read it first) ───────────
_SECRET_PATTERNS = [
    (re.compile(r"(chirpb?-|chirp-cam-)[A-Za-z0-9_\-]{12,}"), "[key]"),
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-]+"), r"\1[token]"),
    (re.compile(r"(?i)((?:password|passwd|pass|secret|token|api_key|apikey|key)[\"']?\s*[:=]\s*[\"']?)[^\s\"',]+"), r"\1[hidden]"),
    (re.compile(r"(://)[^/@\s:]+:[^/@\s]+@"), r"\1***@"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[email]"),
    (re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"), "[ip]"),
]


def scrub(text: str) -> str:
    for pat, rep in _SECRET_PATTERNS:
        text = pat.sub(rep, text)
    return text


@router.get("/diagnostics")
def diagnostics(request: Request):
    from .auth import verify_token
    auth = request.headers.get("authorization", "")
    payload = verify_token(auth[7:].strip()) if auth.lower().startswith("bearer ") else None
    from ..database import SessionLocal
    from ..models import AppSettings, Device
    with SessionLocal() as db:
        s = db.query(AppSettings).first()
        if s and getattr(s, "auth_enabled", False) and not (payload and payload.get("role") == "admin"):
            raise HTTPException(403, "Only this site's admin can attach server logs.")
        devs = db.query(Device).all()
        lines = [f"Chirp {_version()}", f"Stations: {len(devs)}"]
        for d in devs:
            lines.append(f"  {d.name}: {d.status}, {d.device_version or d.birdnet_backend or ''}, last seen {d.last_seen}")
    try:
        from ..services import log_buffer
        recent = [f"{l.get('ts')} {l.get('level')} {l.get('name')}: {l.get('msg')}" for l in log_buffer.get_lines(600)]
    except Exception:  # noqa: BLE001
        recent = []
    lines.append("")
    lines.append("Recent warnings and errors:")
    lines += [l for l in recent if any(f" {w} " in l for w in ("WARNING", "ERROR", "CRITICAL"))][-120:] or ["  (none kept)"]
    return {"text": scrub("\n".join(lines))[:60000]}


# ── Global Admin (hub) ──────────────────────────────────────────────────
admin_router = APIRouter(tags=["admin"])

if MULTI:
    from .admin_panel import get_current_global_admin

    def _summary(m) -> dict:
        return {"id": m.id, "kind": m.kind, "status": _status(m), "name": m.name, "email": m.email,
                "username": m.username, "site": m.site, "origin": m.origin, "page": m.page,
                "created_at": m.created_at.isoformat() + "Z",
                "updated_at": (m.updated_at or m.created_at).isoformat() + "Z",
                "preview": (m.message or "")[:160], "last_from": m.last_from or "user",
                "admin_unread": bool(m.admin_unread), "files": len(m.attachments or [])}

    @admin_router.get("")
    def list_threads(status: str = "open", kind: str = "", q: str = "", origin: str = "",
                     offset: int = 0, limit: int = 50, admin=Depends(get_current_global_admin)):
        from sqlalchemy import func
        reg = RegistrySessionLocal()
        try:
            rows = reg.query(SupportMessage).order_by(func.coalesce(SupportMessage.updated_at, SupportMessage.created_at).desc()).all()
            def keep(m):
                st = _status(m)
                if status != "all" and st != status:
                    return False
                if status == "all" and st == "deleted":
                    return False
                if kind and m.kind != kind:
                    return False
                if origin == "hosted" and (m.origin or "ourchirp.com") != "ourchirp.com":
                    return False
                if origin == "self" and (m.origin or "ourchirp.com") == "ourchirp.com":
                    return False
                if q:
                    hay = " ".join(str(getattr(m, k) or "") for k in ("message", "name", "email", "username", "site", "origin")).lower()
                    if q.lower() not in hay:
                        return False
                return True
            hits = [m for m in rows if keep(m)]
            counts = {s: 0 for s in STATUSES}
            for m in rows:
                counts[_status(m)] = counts.get(_status(m), 0) + 1
            return {"total": len(hits), "counts": counts,
                    "items": [_summary(m) for m in hits[max(0, offset):max(0, offset) + max(1, min(limit, 200))]]}
        finally:
            reg.close()

    @admin_router.get("/stats")
    def stats(admin=Depends(get_current_global_admin)):
        from ..registry_models import SiteRequest
        reg = RegistrySessionLocal()
        try:
            sup = {}
            unread = 0
            for m in reg.query(SupportMessage).all():
                k = sup.setdefault(m.kind or "other", {s: 0 for s in STATUSES})
                k[_status(m)] += 1
                unread += 1 if (m.admin_unread and _status(m) == "open") else 0
            req = {}
            for r in reg.query(SiteRequest).all():
                k = req.setdefault(r.kind or "hosted", {"pending": 0, "approved": 0, "denied": 0})
                k[r.status if r.status in k else "pending"] += 1
            totals = {s: sum(v[s] for v in sup.values()) for s in STATUSES}
            return {"support": sup, "support_totals": totals, "unread": unread, "requests": req,
                    "kinds": KINDS}
        finally:
            reg.close()

    @admin_router.get("/{thread_id}")
    def admin_thread(thread_id: str, admin=Depends(get_current_global_admin)):
        reg = RegistrySessionLocal()
        try:
            m = reg.query(SupportMessage).filter(SupportMessage.id == thread_id).first()
            if not m:
                raise HTTPException(404, "Not found")
            if m.admin_unread:
                m.admin_unread = False
                reg.commit()
            return _thread(reg, m, for_admin=True)
        finally:
            reg.close()

    @admin_router.post("/{thread_id}/reply", status_code=201)
    async def admin_reply(thread_id: str, body: str = Form(""), files: List[UploadFile] = File(default=[]),
                          admin=Depends(get_current_global_admin)):
        body = (body or "").strip()
        if not body and not any(f.filename for f in files or []):
            raise HTTPException(400, "Write a reply first.")
        reg = RegistrySessionLocal()
        try:
            m = reg.query(SupportMessage).filter(SupportMessage.id == thread_id).first()
            if not m:
                raise HTTPException(404, "Not found")
            if not m.token:                       # old single message: make it a conversation
                m.token = secrets.token_urlsafe(24)
            att = await _save_files(m.id, files)
            reg.add(SupportReply(message_id=m.id, author="admin", author_name=getattr(admin, "username", None),
                                 body=body or "(files)", attachments=att or None))
            m.updated_at, m.last_from, m.admin_unread = datetime.utcnow(), "admin", False
            if _status(m) == "deleted":
                m.status = "open"
            reg.commit()
            if m.email:
                _email_person(m.email, "Chirp support replied", body or "(files attached)")
            return _thread(reg, m, for_admin=True)
        finally:
            reg.close()

    class StatusIn(BaseModel):
        status: Optional[str] = None
        done: Optional[bool] = None

    @admin_router.patch("/{thread_id}")
    def set_status(thread_id: str, body: StatusIn, admin=Depends(get_current_global_admin)):
        reg = RegistrySessionLocal()
        try:
            m = reg.query(SupportMessage).filter(SupportMessage.id == thread_id).first()
            if not m:
                raise HTTPException(404, "Message not found")
            st = body.status if body.status in STATUSES else ("done" if body.done else "open" if body.done is not None else None)
            if not st:
                raise HTTPException(400, "status is open, done or deleted")
            m.status, m.done, m.updated_at = st, st == "done", datetime.utcnow()
            reg.commit()
            return _summary(m)
        finally:
            reg.close()

    @admin_router.delete("/{thread_id}", status_code=204)
    def remove(thread_id: str, purge: int = 0, admin=Depends(get_current_global_admin)):
        reg = RegistrySessionLocal()
        try:
            m = reg.query(SupportMessage).filter(SupportMessage.id == thread_id).first()
            if not m:
                return
            if purge:
                reg.query(SupportReply).filter(SupportReply.message_id == m.id).delete()
                reg.delete(m)
                reg.commit()
                shutil.rmtree(_files_dir(thread_id), ignore_errors=True)
            else:
                m.status, m.updated_at = "deleted", datetime.utcnow()
                reg.commit()
        finally:
            reg.close()

    @admin_router.get("/{thread_id}/files/{fid}")
    def admin_file(thread_id: str, fid: str, admin=Depends(get_current_global_admin)):
        p = _file_path(thread_id, fid)
        if not p:
            raise HTTPException(404, "File not found")
        return FileResponse(p, filename=p.split("__", 1)[1])
