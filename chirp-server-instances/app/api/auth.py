"""
Chirp Server — Authentication API
JWT-based auth. Enable via CHIRP_AUTH_ENABLED=true in .env.
Default admin credentials: admin / (set CHIRP_ADMIN_PASSWORD env var, default: chirp-admin).
"""
import logging
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import User, ActivityLog
from ..services.activity_log import log_activity

logger = logging.getLogger("chirp.auth")

def _version_key(v: str) -> tuple:
    """"0.5.16.r" -> (0, 5, 16, 18); letters count like a, b, ... z, aa."""
    import re as _re
    m = _re.match(r"^(\d+)\.(\d+)\.(\d+)(?:\.([a-z]+))?$", (v or "").strip())
    if not m:
        return (-1,)
    n = 0
    for ch in m.group(4) or "":
        n = n * 26 + (ord(ch) - 96)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)), n)

router = APIRouter()

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


# ── Lazy imports (PyJWT/passlib only loaded if auth is enabled) ────────────────
import bcrypt as _bcrypt_lib

class _BcryptWrapper:
    """Direct bcrypt wrapper — avoids passlib version incompatibility with bcrypt 4.x.
    Hash format is identical so existing hashed passwords continue to work."""
    def hash(self, password: str) -> str:
        return _bcrypt_lib.hashpw(password[:72].encode(), _bcrypt_lib.gensalt()).decode()

    def verify(self, password: str, hashed: str) -> bool:
        try:
            return _bcrypt_lib.checkpw(password[:72].encode(), hashed.encode())
        except Exception:
            return False

_crypt_instance = _BcryptWrapper()

def _get_crypt():
    return _crypt_instance


def _get_jwt():
    # PyJWT (python-jose is unmaintained and has an unpatched critical CVE).
    # Tokens are plain HS256 either way, so ones issued before the switch
    # still verify. PyJWT warns when CHIRP_SECRET_KEY is under 32 bytes;
    # that warning would repeat on every request, so it's silenced here.
    import warnings
    import jwt
    warnings.filterwarnings("ignore", message="The HMAC key is")
    return jwt, jwt.PyJWTError


def create_access_token(data: dict, expires_minutes: int = 720) -> str:
    jwt, _ = _get_jwt()
    payload = {**data, "exp": datetime.utcnow() + timedelta(minutes=expires_minutes)}
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


REMEMBER_DAYS = 30          # a sign-in lasts this long, and renews itself while in use
SESSION_MINUTES = 720       # when a client asks not to stay signed in


def carried_minutes(request) -> int:
    """Lifetime for a token re-issued to the same person (switching, joining
    or making a location): what's left of the current sign-in, so Stay
    signed in survives the switch. At least SESSION_MINUTES."""
    h = request.headers.get("Authorization", "") if request is not None else ""
    p = verify_token(h[7:]) if h.startswith("Bearer ") else None
    exp = (p or {}).get("exp")
    if not exp:
        return SESSION_MINUTES
    left = int((float(exp) - time.time()) / 60)
    return max(SESSION_MINUTES, min(left, REMEMBER_DAYS * 1440))


def verify_token(token: str) -> Optional[dict]:
    jwt, JWTError = _get_jwt()
    try:
        return jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    except Exception:
        return None


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    """Returns current user if token valid, or None if auth disabled."""
    # Always try to use the token if provided
    if token:
        payload = verify_token(token)
        if payload:
            user = db.query(User).filter(User.username == payload.get("sub")).first()
            if user and user.active:
                return user

    # Check if auth enforcement is required
    try:
        from ..models import AppSettings
        s = db.query(AppSettings).first()
        auth_on = bool(s.auth_enabled) if (s and s.auth_enabled is not None) else settings.auth_enabled
    except Exception:
        auth_on = settings.auth_enabled

    if auth_on:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return None


def who_is(request, user) -> tuple:
    """(username, is_admin) for a request. The site's own user row when there
    is one; otherwise the signed token's name and role (a multi-site member
    with no row at this site); no token at all means sign-in is off: one
    household, full access."""
    if user is not None:
        return user.username, user.role == "admin"
    auth = request.headers.get("Authorization", "")
    payload = verify_token(auth[7:]) if auth.startswith("Bearer ") else None
    if payload:
        return payload.get("sub"), payload.get("role") == "admin"
    return None, True


def require_admin(user: Optional[User] = Depends(get_current_user)):
    if user is None:
        return None   # auth disabled
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


# ── Startup: ensure admin user exists ────────────────────────────────────────

def ensure_default_admin(db: Session):
    """Create default admin user if none exists."""
    if not db.query(User).filter(User.role == "admin").first():
        pwd = settings.admin_password
        hashed = _get_crypt().hash(pwd)
        admin = User(
            id="admin",
            username="admin",
            email="admin@chirp.local",
            hashed_pw=hashed,
            role="admin",
        )
        db.add(admin)
        db.commit()
        logger.info("Created default admin user (username=admin)")


# ── Endpoints ─────────────────────────────────────────────────────────────────

class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str
    role: str


class UserCreate(BaseModel):
    username: str
    email: Optional[str] = None
    password: str
    role: str = "viewer"


class UserOut(BaseModel):
    id: str
    username: str
    email: Optional[str]
    role: str
    active: bool
    pending_approval: Optional[bool] = False
    created_at: datetime
    last_login: Optional[datetime]
    class Config: from_attributes = True


import time
from collections import defaultdict

# Real, in-memory brute-force protection — confirmed genuinely missing
# (activity_log.py records failed attempts for audit, but nothing
# actually blocked repeated ones). In-memory rather than a distributed
# rate limiter, deliberately: matches how this project is actually
# deployed, a single self-hosted instance, not a horizontally-scaled
# fleet where in-process state wouldn't be shared across replicas.
_failed_login_attempts: dict = defaultdict(list)  # key -> [timestamp, ...]
LOGIN_MAX_ATTEMPTS = 5
LOGIN_WINDOW_SECONDS = 300  # 5 minutes
# One address trying many user names (password spraying): 30 failures in
# 15 minutes blocks that address for every name.
_failed_by_ip: dict = defaultdict(list)
LOGIN_IP_MAX = 30
LOGIN_IP_WINDOW = 900
# Sign-up attempts from one address: 10 an hour.
_signups_by_ip: dict = defaultdict(list)
SIGNUP_IP_MAX = 10
SIGNUP_IP_WINDOW = 3600


def _note_failed_login(key: str, username: str = ""):
    ip = key.rsplit(":", 1)[-1] if ":" in key else key
    now = time.time()
    _failed_login_attempts[key].append(now)
    _failed_by_ip[ip].append(now)
    from ..security import note
    note("failed_login", ip, (username or "")[:40])


def check_signup_rate(request) -> None:
    """429 after SIGNUP_IP_MAX sign-up attempts from one address in an hour."""
    if request is None:
        return
    ip = client_address(request)
    now = time.time()
    recent = [t for t in _signups_by_ip[ip] if now - t < SIGNUP_IP_WINDOW]
    if len(recent) >= SIGNUP_IP_MAX:
        _signups_by_ip[ip] = recent
        from ..security import note
        note("signup_limited", ip)
        raise HTTPException(status_code=429, detail="Too many new accounts from this address. Try again in an hour.")
    recent.append(now)
    _signups_by_ip[ip] = recent


# ── Username matching ────────────────────────────────────────────────────
# iPhone keyboards capitalise the first letter and can add a trailing
# space, so "Josh " must find "josh". An exact match wins; otherwise a
# single case-insensitive match is accepted (two accounts differing only
# by case stay exact-only). New usernames are checked case-insensitively.
def find_by_username(db, model, name):
    name = (name or "").strip()
    if not name:
        return None
    user = db.query(model).filter(model.username == name).first()
    if user:
        return user
    hits = db.query(model).filter(func.lower(model.username) == name.lower()).limit(2).all()
    return hits[0] if len(hits) == 1 else None


def username_taken(db, model, name) -> bool:
    return db.query(model).filter(func.lower(model.username) == (name or "").strip().lower()).first() is not None


def _login_rate_limit_key(username: str, request: Request) -> str:
    # Keyed by username + client IP together, not either alone — username
    # alone would let an attacker distributed across many IPs still lock
    # out a legitimate account globally; IP alone would let one attacker
    # cycle through many different usernames with no real per-account limit.
    #
    # Behind Caddy/Cloudflare every request arrives from the proxy, so the
    # socket address is the same for everyone: one person's typos locked
    # that username for every phone. Use the address the proxy reports.
    return f"{(username or '').strip().lower()}:{client_address(request)}"


def client_address(request: Request) -> str:
    """The caller's address: Cloudflare's CF-Connecting-IP, else the first
    X-Forwarded-For hop (Caddy sets it), else the socket address."""
    h = request.headers
    ip = (h.get("cf-connecting-ip") or "").strip()
    if not ip:
        ip = (h.get("x-forwarded-for") or "").split(",")[0].strip()
    if not ip:
        ip = request.client.host if request.client else "unknown"
    return ip[:64]


def _check_login_rate_limit(key: str):
    now = time.time()
    ip = key.rsplit(":", 1)[-1] if ":" in key else key
    by_ip = [t for t in _failed_by_ip[ip] if now - t < LOGIN_IP_WINDOW]
    _failed_by_ip[ip] = by_ip
    if len(by_ip) >= LOGIN_IP_MAX:
        from ..security import note
        note("login_blocked", ip, "address")
        raise HTTPException(status_code=429, detail="Too many failed sign-ins from this address. Try again later.")
    attempts = [t for t in _failed_login_attempts[key] if now - t < LOGIN_WINDOW_SECONDS]
    _failed_login_attempts[key] = attempts
    if len(attempts) >= LOGIN_MAX_ATTEMPTS:
        from ..security import note
        note("login_blocked", ip, key.rsplit(":", 1)[0][:40])
        retry_after = int(LOGIN_WINDOW_SECONDS - (now - attempts[0]))
        raise HTTPException(
            status_code=429,
            detail=f"Too many failed login attempts. Try again in {max(retry_after, 1)} seconds.",
        )


@router.post("/login", response_model=TokenOut)
def login(request: Request, form: OAuth2PasswordRequestForm = Depends(),
          remember_me: bool = Form(False)):
    """
    Multi-instance addition (see ARCHITECTURE.md): authenticates against
    the real registry (GlobalUser), not any per-instance User table —
    this has to run BEFORE an instance is selected, so it can't go
    through the now-overridden get_db (which requires one). Uses its
    own registry session directly rather than Depends(get_registry_db)
    for the same reason login never used Depends(get_db) implicitly
    doing the wrong thing here would be an easy, dangerous mistake to
    make later — being explicit here is deliberate.

    If the authenticated person has exactly one real membership, the
    issued token includes that instance as already-active (the real
    "first iteration: one instance per user" case) — one login step
    gets them all the way in, same as today. With zero or multiple
    memberships, active_instance_id is left unset; the frontend needs a
    real "choose or create a location" step, and every instance-scoped
    endpoint will correctly reject requests until POST
    /api/v1/instances/switch (or /create, or /join) sets one.
    """
    from ..registry_db import RegistrySessionLocal
    from ..registry_models import GlobalUser, Membership

    rate_limit_key = _login_rate_limit_key(form.username, request)
    _check_login_rate_limit(rate_limit_key)

    reg_db = RegistrySessionLocal()
    try:
        crypt = _get_crypt()
        user = find_by_username(reg_db, GlobalUser, form.username)
        if not user or not crypt.verify(form.password, user.hashed_pw):
            _note_failed_login(rate_limit_key, form.username)
            raise HTTPException(status_code=401, detail="Invalid credentials")
        if not user.active:
            raise HTTPException(status_code=403, detail="Account disabled")

        _failed_login_attempts.pop(rate_limit_key, None)
        user.last_login = datetime.utcnow()
        reg_db.commit()

        memberships = reg_db.query(Membership).filter(Membership.user_id == user.id).all()
        expires = REMEMBER_DAYS * 1440 if remember_me else SESSION_MINUTES
        claims = {"sub": user.username, "global_user_id": user.id}
        role_for_token = "viewer"
        if len(memberships) == 1:
            claims["active_instance_id"] = memberships[0].instance_id
            role_for_token = memberships[0].role
        # Bug: role_for_token was computed above but never actually added
        # to claims, so the issued JWT never carried a "role" at all —
        # any code trusting payload.get("role") (e.g. the iNaturalist
        # submit/comment endpoints) always fell back to "viewer" for
        # everyone. Those endpoints now do a live DB lookup instead of
        # trusting this claim, but it's still included here since other
        # code may reasonably expect it and it's genuinely free to set.
        claims["role"] = role_for_token
        token = create_access_token(claims, expires_minutes=expires)
        return TokenOut(access_token=token, username=user.username, role=role_for_token)
    finally:
        reg_db.close()


WATCH_TOKEN_DAYS = 30


@router.post("/watch-token")
def watch_token(token: str = Depends(oauth2_scheme), current_user=Depends(get_current_user)):
    """
    Sign-in for the Apple Watch app. The iPhone app asks for one when it
    opens and passes it to the watch. It lasts 30 days and only works for
    Live Detect (main.py's AuthMiddleware enforces that).
    """
    if current_user is None:
        return {"access_token": None, "auth_required": False}
    payload = verify_token(token) if token else None
    if not payload:
        raise HTTPException(status_code=401, detail="Not authenticated")
    if payload.get("scope") in ("watch", "demo"):
        raise HTTPException(status_code=403, detail="This sign-in can't make a watch one")
    claims = {k: payload[k] for k in ("sub", "global_user_id", "active_instance_id", "role") if k in payload}
    claims["scope"] = "watch"
    return {"access_token": create_access_token(claims, expires_minutes=WATCH_TOKEN_DAYS * 1440),
            "expires_days": WATCH_TOKEN_DAYS, "auth_required": True}


LITE_TOKEN_DAYS = 90


@router.post("/lite-token")
def lite_token(token: str = Depends(oauth2_scheme), current_user=Depends(get_current_user)):
    """
    Sign-in for the Chirp Lite iPhone app: read-only (main.py's lite_may_use)
    and good for 90 days. The app swaps its password sign-in for one, then
    renews it with itself while it's in use.
    """
    if current_user is None:
        return {"access_token": None, "auth_required": False}
    payload = verify_token(token) if token else None
    if not payload:
        raise HTTPException(status_code=401, detail="Not authenticated")
    if payload.get("scope") not in (None, "lite"):
        raise HTTPException(status_code=403, detail="This sign-in can't make a Chirp Lite one")
    claims = {k: payload[k] for k in ("sub", "global_user_id", "active_instance_id", "role") if k in payload}
    claims["scope"] = "lite"
    return {"access_token": create_access_token(claims, expires_minutes=LITE_TOKEN_DAYS * 1440),
            "expires_days": LITE_TOKEN_DAYS, "auth_required": True}


# ── The public demo (services/demo.py) ─────────────────────────────────────
# "Try the demo" signs anyone in, without a password, as the demo location's
# read-only visitor for a few hours. main.py's demo_may_use keeps it to
# looking around and Live Detect.
DEMO_TOKEN_MINUTES = 6 * 60
DEMO_IP_MAX = 30                 # demo sign-ins per address per hour
_demo_by_ip: dict = defaultdict(list)


def _demo_target():
    """(global user, instance) for the demo, or None when there isn't one."""
    try:
        from ..registry_db import RegistrySessionLocal
        from ..registry_models import GlobalUser, Instance, Membership
    except ImportError:
        return None
    from ..services.demo import DEMO_USER
    reg = RegistrySessionLocal()
    try:
        inst = reg.query(Instance).filter(Instance.is_demo == True).first()  # noqa: E712
        user = reg.query(GlobalUser).filter(GlobalUser.username == DEMO_USER).first()
        if not inst or not user or not reg.query(Membership).filter(
                Membership.user_id == user.id, Membership.instance_id == inst.id).first():
            return None
        return user.id, inst.id
    except Exception:
        return None
    finally:
        reg.close()


def payload_scope(request: Request):
    """The scope of the request's sign-in ("demo", "lite", …), or None."""
    h = request.headers.get("Authorization", "")
    p = verify_token(h[7:]) if h.startswith("Bearer ") else None
    return (p or {}).get("scope")


@router.post("/me/renew")
def renew_sign_in(request: Request):
    """A fresh REMEMBER_DAYS sign-in for the same person and location. The
    app calls this as it opens, so anyone who uses it at least once a month
    stays signed in. Only full sign-ins renew (not watch, TV, Lite or demo
    ones), and only while the account is still active."""
    from ..registry_db import RegistrySessionLocal
    from ..registry_models import GlobalUser
    h = request.headers.get("Authorization", "")
    p = verify_token(h[7:]) if h.startswith("Bearer ") else None
    if not p or p.get("scope") or not p.get("global_user_id"):
        raise HTTPException(401, "Not signed in")
    reg = RegistrySessionLocal()
    try:
        g = reg.get(GlobalUser, p["global_user_id"])
        if not g or not g.active or g.username != p.get("sub"):
            raise HTTPException(401, "Not signed in")
    finally:
        reg.close()
    claims = {k: v for k, v in p.items() if k not in ("exp", "iat")}
    return {"access_token": create_access_token(claims, expires_minutes=REMEMBER_DAYS * 1440),
            "token_type": "bearer", "expires_days": REMEMBER_DAYS}


@router.get("/demo")
def demo_available():
    return {"available": _demo_target() is not None}


@router.post("/demo")
def demo_sign_in(request: Request):
    target = _demo_target()
    if not target:
        raise HTTPException(status_code=404, detail="The demo isn't available right now.")
    ip = client_address(request)
    now = time.time()
    recent = [t for t in _demo_by_ip[ip] if now - t < 3600]
    if len(recent) >= DEMO_IP_MAX:
        _demo_by_ip[ip] = recent
        raise HTTPException(status_code=429, detail="Too many demo sign-ins from this address. Try again later.")
    _demo_by_ip[ip] = recent + [now]
    from ..services.demo import DEMO_USER
    gid, iid = target
    token = create_access_token({"sub": DEMO_USER, "global_user_id": gid, "active_instance_id": iid,
                                 "role": "viewer", "scope": "demo"}, expires_minutes=DEMO_TOKEN_MINUTES)
    return {"access_token": token, "token_type": "bearer", "username": DEMO_USER, "role": "viewer",
            "demo": True, "expires_minutes": DEMO_TOKEN_MINUTES}


UI_MODES = ("lite", "pro")
# Dashboard views. A user still on an old name (simplified, detailed) or none
# sees the picker once.
DASHBOARD_MODES = ("standard", "advanced")


def ui_mode_for(user) -> str:
    """Chirp Lite or Chirp Pro for this person at this site: their choice if
    they've made one, else Lite for viewers and Pro for admins and submitters."""
    chosen = getattr(user, "ui_mode", None)
    if chosen in UI_MODES:
        return chosen
    return "lite" if getattr(user, "role", None) == "viewer" else "pro"


@router.get("/me")
def get_me(current_user=Depends(get_current_user)):
    if current_user is None:
        # Auth is disabled — return username=null and auth_required=false
        return {"id": "anon", "username": None, "role": "admin",
                "active": True, "auth_required": False, "ui_mode": "pro", "ui_mode_chosen": False,
                "created_at": datetime.utcnow().isoformat(), "last_login": None}
    # User is authenticated (either auth enabled with valid token,
    # or auth disabled but a valid token was provided anyway)
    from ..config import settings as cfg
    from ..database import SessionLocal
    auth_on = cfg.auth_enabled
    try:
        from ..models import AppSettings
        with SessionLocal() as db:
            s = db.query(AppSettings).first()
            if s and s.auth_enabled is not None:
                auth_on = bool(s.auth_enabled)
    except Exception:
        pass
    return {"id": current_user.id, "username": current_user.username,
            "role": current_user.role, "active": current_user.active,
            "auth_required": auth_on,
            "email": current_user.email,
            "notify_new_bird":     getattr(current_user, "notify_new_bird", True),
            "notify_daily_digest": getattr(current_user, "notify_daily_digest", False),
            "dashboard_mode": getattr(current_user, "dashboard_mode", None),
            "ui_mode": ui_mode_for(current_user),
            "ui_mode_chosen": getattr(current_user, "ui_mode", None) in UI_MODES,
            "last_seen_whats_new_version": getattr(current_user, "last_seen_whats_new_version", None),
            "created_at": current_user.created_at.isoformat() if current_user.created_at else None,
            "last_login": current_user.last_login.isoformat() if current_user.last_login else None}



def _verify_account_password(username: str, password: str) -> bool:
    """Checks the sign-in (GlobalUser) password."""
    from ..registry_db import RegistrySessionLocal
    from ..registry_models import GlobalUser
    reg = RegistrySessionLocal()
    try:
        g = reg.query(GlobalUser).filter(GlobalUser.username == username).first()
        return bool(g and _get_crypt().verify(password, g.hashed_pw))
    finally:
        reg.close()


def set_account_password(username: str, hashed_pw: str) -> None:
    """One password per person: sets the sign-in password and the copy on
    every site they belong to (sites keep a local user row for their own
    code; older members had a separate per-site password there)."""
    from sqlalchemy.orm import sessionmaker
    from ..registry_db import RegistrySessionLocal
    from ..registry_models import GlobalUser, Membership
    from ..instance_registry import get_engine_for_instance
    reg = RegistrySessionLocal()
    try:
        g = reg.query(GlobalUser).filter(GlobalUser.username == username).first()
        if not g:
            return
        g.hashed_pw = hashed_pw
        reg.commit()
        for m in reg.query(Membership).filter(Membership.user_id == g.id).all():
            try:
                db = sessionmaker(bind=get_engine_for_instance(m.instance.db_filename))()
                try:
                    u = db.query(User).filter(User.username == username).first()
                    if u:
                        u.hashed_pw = hashed_pw
                        db.commit()
                finally:
                    db.close()
            except Exception as e:
                logger.warning("Password sync skipped site %s: %s", m.instance_id, e)
    finally:
        reg.close()


class RegisterRequest(BaseModel):
    username: str
    email: Optional[str] = None
    password: str
    invite_code: Optional[str] = None      # optional: register and join a location in one step
    member_password: Optional[str] = None  # ignored; older clients sent a separate per-site password


@router.post("/register", status_code=201)
def register(body: RegisterRequest, request: Request = None):
    """
    Multi-instance addition (see ARCHITECTURE.md): creates a real
    GlobalUser identity in the registry, not a per-instance User —
    same reasoning as login, this has to work before any instance is
    selected. The old single-instance version's pending_approval
    workflow doesn't apply at this layer anymore: there's no instance
    to be approved INTO yet, since registering here only creates a
    login, not membership in anything. A freshly registered account can
    log in immediately; what they can't do yet is see any real data,
    since they have zero memberships until they create or join an
    instance (see api/instances.py). An instance's own admin
    approving who gets ADDED to it is exactly what the invite-code
    join flow already is — a real, if different, replacement for the
    same underlying need chirp-server's pending_approval field met
    before.

    invite_code (optional) folds POST /instances/join into this same
    call — requested directly, so someone can register straight into
    a location from a single form instead of needing to register,
    log in, then separately join. Reuses join_instance's exact own
    logic (Membership + synced local User row, viewer role, no
    separate approval step — joining via a real invite code already
    was self-approving before this, this doesn't change that), and
    notifies that location's global admins by email, using that
    location's own SMTP config to send it (there's no server-wide SMTP
    settings layer this could use instead — see RegistrySettings'
    own docstring for the same reasoning applied to Tailscale). Silently
    skipped if that location has no SMTP configured, same as every
    other notification email in this app already does.
    """
    check_signup_rate(request)
    from ..registry_db import RegistrySessionLocal
    from ..registry_models import GlobalUser, Instance, Membership

    if len(body.password) < 6:
        raise HTTPException(400, "Password must be at least 6 characters")

    reg_db = RegistrySessionLocal()
    try:
        body.username = body.username.strip()
        if not body.username:
            raise HTTPException(400, "Username required")
        if username_taken(reg_db, GlobalUser, body.username):
            raise HTTPException(400, "Username already taken")

        instance = None
        if body.invite_code:
            instance = reg_db.query(Instance).filter(Instance.invite_code == body.invite_code.strip().upper()).first()
            if instance and getattr(instance, "is_demo", False):
                instance = None
            if not instance:
                # Checked before creating anything — an invalid code
                # shouldn't leave behind an orphan account with
                # nothing to log into.
                raise HTTPException(status_code=404, detail="Invalid invite code.")

        user = GlobalUser(
            username=body.username,
            email=body.email,
            hashed_pw=_get_crypt().hash(body.password),
        )
        reg_db.add(user)
        reg_db.commit()
        reg_db.refresh(user)
        logger.info("New global account registered: %s", body.username)

        if not instance:
            return {"status": "ok", "message": "Account created. Log in, then create a new location or join one with an invite code."}

        membership = Membership(user_id=user.id, instance_id=instance.id, role="viewer")
        reg_db.add(membership)
        reg_db.commit()

        from ..instance_registry import get_engine_for_instance
        from sqlalchemy.orm import sessionmaker
        engine = get_engine_for_instance(instance.db_filename)
        InstanceSession = sessionmaker(bind=engine)
        inst_db = InstanceSession()
        try:
            local_user = User(
                username=user.username, email=user.email,
                hashed_pw=user.hashed_pw, role="viewer",   # same password as the account
            )
            inst_db.add(local_user)
            inst_db.commit()

            try:
                admin_emails = [
                    m.email for m in reg_db.query(GlobalUser)
                    .join(Membership, Membership.user_id == GlobalUser.id)
                    .filter(Membership.instance_id == instance.id, GlobalUser.is_global_admin == True)  # noqa: E712
                    .all()
                    if m.email
                ]
                if not admin_emails:
                    admin_emails = [
                        gu.email for gu in reg_db.query(GlobalUser).filter(GlobalUser.is_global_admin == True).all()  # noqa: E712
                        if gu.email
                    ]
                if admin_emails:
                    from ..services.email_service import notify_new_registration
                    notify_new_registration(inst_db, user.username, user.email, to_emails=admin_emails,
                                             pending_approval=False, instance_name=instance.name)
            except Exception as e:
                logger.warning("Could not send new-registration notification for %s joining %s: %s", user.username, instance.name, e)
        finally:
            inst_db.close()

        token = create_access_token({
            "sub": user.username, "global_user_id": user.id,
            "active_instance_id": instance.id,
        })
        logger.info("User %s registered and joined instance %s via invite code in one step", user.username, instance.id)
        return TokenOut(access_token=token, username=user.username, role="viewer")
    finally:
        reg_db.close()


@router.post("/users/{user_id}/approve")
def approve_user(user_id: str, current_user=Depends(require_admin), db: Session = Depends(get_db)):
    """Admin: approve a pending registration."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(404, "User not found")
    user.active = True
    user.pending_approval = False
    db.commit()
    return {"status": "approved", "username": user.username}


@router.get("/users", response_model=list[UserOut])
def list_users(current_user=Depends(require_admin), db: Session = Depends(get_db)):
    return db.query(User).order_by(User.pending_approval.desc(), User.created_at.desc()).all()


@router.post("/users", response_model=UserOut, status_code=201)
def create_user(body: UserCreate, current_user=Depends(require_admin), db: Session = Depends(get_db)):
    body.username = body.username.strip()
    if not body.username:
        raise HTTPException(400, "Username required")
    if username_taken(db, User, body.username):
        raise HTTPException(400, "Username already exists")
    import uuid
    user = User(id=str(uuid.uuid4()), username=body.username, email=body.email,
                hashed_pw=_get_crypt().hash(body.password), role=body.role)
    db.add(user); db.commit(); db.refresh(user)
    return user


@router.put("/users/{user_id}/password")
def change_password(user_id: str, body: dict, current_user=Depends(require_admin),
                    db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user: raise HTTPException(404, "User not found")
    user.hashed_pw = _get_crypt().hash(body["password"])
    db.commit()
    set_account_password(user.username, user.hashed_pw)
    return {"status": "ok"}


@router.put("/users/{user_id}/active")
def set_user_active(user_id: str, body: dict, current_user=Depends(require_admin),
                    db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user: raise HTTPException(404, "User not found")
    user.active = body.get("active", True)
    db.commit()
    return {"status": "ok"}


@router.delete("/users/{user_id}", status_code=204)
def delete_user(user_id: str, current_user=Depends(require_admin), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user: raise HTTPException(404, "Not found")
    db.delete(user); db.commit()


@router.put("/users/{user_id}/role")
def change_user_role(user_id: str, body: dict, current_user=Depends(require_admin),
                     db: Session = Depends(get_db)):
    """Admin: change a user's role."""
    new_role = body.get("role", "viewer")
    if new_role not in ("admin", "submitter", "viewer"):
        raise HTTPException(400, "Role must be admin, submitter, or viewer")
    user = db.query(User).filter(User.id == user_id).first()
    if not user: raise HTTPException(404, "User not found")
    # Prevent removing the last admin
    if user.role == "admin" and new_role != "admin":
        admin_count = db.query(User).filter(User.role == "admin", User.active == True).count()
        if admin_count <= 1:
            raise HTTPException(400, "Cannot demote the last admin account")
    user.role = new_role
    db.commit()
    return {"ok": True, "username": user.username, "role": user.role}

@router.put("/me/notification-prefs")
def update_notification_prefs(body: dict, request: Request, db: Session = Depends(get_db)):
    """Save per-user notification preferences.

    Identifies the user by:
      1. JWT Bearer token in Authorization header (auth enabled)
      2. Default admin user (auth disabled / open access)
    """
    user = None

    # Try JWT first
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:]
        payload = verify_token(token)
        if payload and payload.get("sub"):
            user = db.query(User).filter(User.username == payload["sub"]).first()

    # Fall back to default admin when auth is disabled or no token sent
    if user is None:
        user = db.query(User).filter(User.username == "admin").first()

    if user is None:
        raise HTTPException(status_code=404, detail="No user found to save preferences to")

    if "notify_new_bird" in body:
        user.notify_new_bird = bool(body["notify_new_bird"])
    if "notify_daily_digest" in body:
        user.notify_daily_digest = bool(body["notify_daily_digest"])
    db.commit()
    return {"ok": True, "notify_new_bird": user.notify_new_bird, "notify_daily_digest": user.notify_daily_digest}



# ── User self-service profile ──────────────────────────────────────────────────

class ProfileUpdateRequest(BaseModel):
    display_name:        Optional[str]  = None
    email:               Optional[str]  = None
    current_password:    Optional[str]  = None
    new_password:        Optional[str]  = None
    notify_new_bird:     Optional[bool] = None
    notify_daily_digest: Optional[bool] = None
    dashboard_mode:      Optional[str]  = None  # 'standard' | 'advanced'
    ui_mode:             Optional[str]  = None  # 'lite' | 'pro' (Chirp Lite or Chirp Pro)
    last_seen_whats_new_version: Optional[str] = None
    inat_api_token:      Optional[str]  = None  # per-user iNat token (submitters)
    inat_username:       Optional[str]  = None  # per-user OAuth auto-refresh — this user's own iNat account
    inat_password:       Optional[str]  = None
    inat_oauth_client_id: Optional[str] = None
    inat_oauth_client_secret: Optional[str] = None


@router.get("/me/profile")
def get_my_profile(request: Request, db: Session = Depends(get_db)):
    """Return the current user's full profile for the self-service page."""
    user = None
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        payload = verify_token(auth_header[7:])
        if payload and payload.get("sub"):
            user = db.query(User).filter(User.username == payload["sub"]).first()
    if user is None:
        user = db.query(User).filter(User.username == "admin").first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    def _mask(v):
        if not v: return ""
        return v[:4] + "****" + v[-4:] if len(v) > 8 else "****"

    return {
        "id":                  user.id,
        "username":            user.username,
        "display_name":        getattr(user, "display_name", None),
        "email":               user.email if user.email and not user.email.endswith("@chirp.local") else "",
        "role":                user.role,
        "created_at":          user.created_at.isoformat() if user.created_at else None,
        "last_login":          user.last_login.isoformat() if user.last_login else None,
        "notify_new_bird":     getattr(user, "notify_new_bird", True),
        "notify_daily_digest": getattr(user, "notify_daily_digest", False),
        "inat_api_token":      _mask(getattr(user, "inat_api_token", None)),
        "has_inat_token":      bool(getattr(user, "inat_api_token", None)),
        "inat_username":       getattr(user, "inat_username", None) or "",
        "has_inat_oauth":      bool(getattr(user, "inat_username", None) and getattr(user, "inat_oauth_client_id", None)),
        "inat_token_set_at":   user.inat_token_set_at.isoformat() if getattr(user, "inat_token_set_at", None) else None,
        "inat_last_refresh_error": getattr(user, "inat_last_refresh_error", None),
        "photo_url":           getattr(user, "photo_url", None),
    }



@router.put("/me/photo")
def update_profile_photo(
    request: Request,
    db: Session = Depends(get_db),
    photo: UploadFile = File(None),
    photo_url: str = Form(None),
):
    """Upload a profile photo (file) or set a photo by URL."""
    user = None
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        payload = verify_token(auth_header[7:])
        if payload and payload.get("sub"):
            user = db.query(User).filter(User.username == payload["sub"]).first()
    if user is None:
        user = db.query(User).filter(User.username == "admin").first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    import os, shutil
    from ..config import settings as cfg

    if photo and photo.filename:
        # Save uploaded photo to data directory
        photos_dir = os.path.join(cfg.data_dir, "user_photos")
        os.makedirs(photos_dir, exist_ok=True)
        ext = os.path.splitext(photo.filename)[-1].lower()
        if ext not in _PHOTO_EXTS:
            ext = ".jpg"
        # One photo per user: drop the old one if it had another extension.
        for old in _PHOTO_EXTS:
            if old != ext:
                try:
                    os.remove(os.path.join(photos_dir, f"{user.id}_photo{old}"))
                except OSError:
                    pass
        dest = os.path.join(photos_dir, f"{user.id}_photo{ext}")
        with open(dest, "wb") as f:
            shutil.copyfileobj(photo.file, f)
        # ?v= changes with each upload, so the day-long cache below
        # doesn't keep showing the previous photo.
        import time as _time
        user.photo_url = f"/api/v1/auth/me/photo/{user.id}{ext}?v={int(_time.time())}"
    elif photo_url:
        user.photo_url = photo_url.strip()

    db.commit()
    return {"ok": True, "photo_url": user.photo_url}


_PHOTO_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".heic")


@router.get("/me/photo/{name}")
def serve_user_photo(name: str):
    """Serve an uploaded profile photo: /me/photo/{user id}{.ext}. (The route
    was "{user_id}{ext:path}", which put the extension inside user_id, so
    every uploaded photo 404'd.)"""
    import os
    import re as _re
    from fastapi.responses import FileResponse
    from ..config import settings as cfg
    user_id, ext = os.path.splitext(name)
    if not _re.fullmatch(r"[A-Za-z0-9-]{1,64}", user_id):
        raise HTTPException(status_code=404, detail="Photo not found")
    photos_dir = os.path.join(cfg.data_dir, "user_photos")
    exts = ([ext.lower()] if ext.lower() in _PHOTO_EXTS else []) + list(_PHOTO_EXTS)
    for e in exts:
        p = os.path.join(photos_dir, f"{user_id}_photo{e}")
        if os.path.exists(p):
            # A user's avatar rarely changes; uploads add ?v= to bust this.
            return FileResponse(p, headers={"Cache-Control": "public, max-age=86400"})
    raise HTTPException(status_code=404, detail="Photo not found")

@router.put("/me/profile")
def update_my_profile(body: ProfileUpdateRequest, request: Request, db: Session = Depends(get_db)):
    """Update the current user's profile — password, email, display name, notifications."""
    user = None
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        payload = verify_token(auth_header[7:])
        if payload and payload.get("sub"):
            user = db.query(User).filter(User.username == payload["sub"]).first()
    if user is None:
        user = db.query(User).filter(User.username == "admin").first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    if payload_scope(request) == "demo":
        # The demo visitor is shared: accept the screen's own settings
        # (dashboard view, tips) without keeping them, refuse the account's.
        if (body.new_password or body.email is not None or body.display_name is not None
                or getattr(body, "inat_api_token", None) is not None):
            raise HTTPException(403, "This is the demo, so account changes are off.")
        return {"ok": True, "username": user.username, "display_name": user.display_name, "email": None}

    crypt = _get_crypt()

    # Password change
    if body.new_password:
        if len(body.new_password) < 6:
            raise HTTPException(400, "Password must be at least 6 characters")
        # When auth is enabled, require current password
        from ..models import AppSettings
        s = db.query(AppSettings).first()
        auth_on = bool(s.auth_enabled) if s and s.auth_enabled is not None else False
        if auth_on:
            if not body.current_password:
                raise HTTPException(400, "Current password is required")
            if not (_verify_account_password(user.username, body.current_password)
                    or crypt.verify(body.current_password, user.hashed_pw)):
                raise HTTPException(400, "Current password is incorrect")
        user.hashed_pw = crypt.hash(body.new_password)
        set_account_password(user.username, user.hashed_pw)
        # Send confirmation email
        try:
            from ..services.email_service import notify_password_changed
            notify_password_changed(db, user.username, user.email or "")
        except Exception:
            pass

    # Display name
    if body.display_name is not None:
        user.display_name = body.display_name.strip() or None

    # Email
    if body.email is not None:
        cleaned = body.email.strip()
        if cleaned and "@" not in cleaned:
            raise HTTPException(400, "Invalid email address")
        user.email = cleaned or None

    # Notification prefs
    if body.notify_new_bird is not None:
        user.notify_new_bird = body.notify_new_bird
    if body.notify_daily_digest is not None:
        user.notify_daily_digest = body.notify_daily_digest
    if body.dashboard_mode is not None:
        # Older copies of the web app still send the old names.
        mode = {"simplified": "standard", "detailed": "advanced"}.get(body.dashboard_mode, body.dashboard_mode)
        if mode not in DASHBOARD_MODES:
            raise HTTPException(status_code=400, detail="dashboard_mode must be 'standard' or 'advanced'")
        user.dashboard_mode = mode
    if body.ui_mode is not None:
        if body.ui_mode not in UI_MODES:
            raise HTTPException(status_code=400, detail="ui_mode must be 'lite' or 'pro'")
        user.ui_mode = body.ui_mode
    if body.last_seen_whats_new_version is not None:
        # Never backwards: an older copy of the web app (cached page, another
        # device) would otherwise make the newer popup show again.
        cur = user.last_seen_whats_new_version
        if not cur or _version_key(body.last_seen_whats_new_version) >= _version_key(cur):
            user.last_seen_whats_new_version = body.last_seen_whats_new_version

    # Per-user iNaturalist token (submitters and admins)
    if body.inat_api_token is not None:
        cleaned_inat = body.inat_api_token.strip()
        # Ignore if sent back masked
        if cleaned_inat and "*" not in cleaned_inat:
            user.inat_api_token = cleaned_inat
        elif not cleaned_inat:
            user.inat_api_token = None  # allow clearing

    # Per-user iNaturalist OAuth auto-refresh credentials — any user can
    # set their own, not just admins, so their token stays fresh using
    # their own real iNaturalist account instead of relying on an admin's
    # global fallback credentials (see InatAuthService.refresh_now).
    if body.inat_username is not None:
        user.inat_username = body.inat_username.strip() or None
    if body.inat_password is not None and "*" not in body.inat_password:
        user.inat_password = body.inat_password.strip() or None
    if body.inat_oauth_client_id is not None:
        user.inat_oauth_client_id = body.inat_oauth_client_id.strip() or None
    if body.inat_oauth_client_secret is not None and "*" not in body.inat_oauth_client_secret:
        user.inat_oauth_client_secret = body.inat_oauth_client_secret.strip() or None

    db.commit()
    return {"ok": True, "username": user.username, "display_name": user.display_name, "email": user.email}


# ── Activity log ────────────────────────────────────────────────────────────
# See services/activity_log.py and models.ActivityLog for exactly what is
# and isn't recorded. Ping/logout are open to any authenticated user (they
# only ever log *their own* activity); the list/summary views are admin-only.

class ActivityPingIn(BaseModel):
    path: str


@router.post("/activity/ping")
def activity_ping(
    body: ActivityPingIn,
    request: Request,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Lightweight page-view beacon, called by the frontend on route change.
    Fire-and-forget by design on the client side — this endpoint always
    returns 200 (activity logging failures are swallowed inside
    log_activity itself, never surfaced as an error the UI has to handle).
    In auth-disabled/single-user mode current_user is None; we still log
    the page view with user=None so a basic access trail exists, since
    there's no concept of "logging in" to distinguish in that mode.
    """
    log_activity(db, "page_view", user=current_user, path=body.path, request=request)
    return {"ok": True}


@router.post("/logout")
def logout(request: Request, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    """
    JWTs are stateless — there's no server-side session to invalidate, the
    frontend just discards the token. This endpoint exists purely to log the
    logout event for the activity log before that happens; best-effort, not
    required for the actual logout to work client-side.
    """
    if current_user is not None:
        log_activity(db, "logout", user=current_user, request=request)
    return {"ok": True}


class ActivityEventOut(BaseModel):
    id: str
    user_id: Optional[str]
    username: Optional[str]
    event_type: str
    path: Optional[str]
    ip_address: Optional[str]
    user_agent: Optional[str]
    created_at: datetime
    class Config: from_attributes = True


@router.get("/activity", response_model=list[ActivityEventOut])
def list_activity(
    user_id: Optional[str] = None,
    event_type: Optional[str] = None,
    since: Optional[datetime] = None,
    until: Optional[datetime] = None,
    limit: int = 100,
    offset: int = 0,
    admin=Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin-only. Paginated, filterable raw activity feed."""
    limit = max(1, min(limit, 500))
    q = db.query(ActivityLog)
    if user_id:
        q = q.filter(ActivityLog.user_id == user_id)
    if event_type:
        q = q.filter(ActivityLog.event_type == event_type)
    if since:
        q = q.filter(ActivityLog.created_at >= since)
    if until:
        q = q.filter(ActivityLog.created_at <= until)
    return (
        q.order_by(ActivityLog.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.get("/activity/count")
def count_activity(
    user_id: Optional[str] = None,
    event_type: Optional[str] = None,
    since: Optional[datetime] = None,
    until: Optional[datetime] = None,
    admin=Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin-only. Total count matching the same filters as /activity, for pagination UI."""
    q = db.query(ActivityLog)
    if user_id:
        q = q.filter(ActivityLog.user_id == user_id)
    if event_type:
        q = q.filter(ActivityLog.event_type == event_type)
    if since:
        q = q.filter(ActivityLog.created_at >= since)
    if until:
        q = q.filter(ActivityLog.created_at <= until)
    return {"count": q.count()}


@router.get("/activity/summary")
def activity_summary(days: int = 30, admin=Depends(require_admin), db: Session = Depends(get_db)):
    """
    Admin-only dashboard summary:
      - per_user: per-account login/page-view counts, last login, online-now flag
      - daily_logins: one count per day for the last `days` days (for a bar/line chart)
      - top_pages: most-visited paths in the window
      - recent_events: last 20 raw events across all users (live-feed style)
      - totals: quick top-line numbers
    """
    from sqlalchemy import func as _func
    days = max(1, min(days, 365))
    window_start = datetime.utcnow() - timedelta(days=days)
    online_cutoff = datetime.utcnow() - timedelta(minutes=5)

    all_users = db.query(User).all()
    login_counts = dict(
        db.query(ActivityLog.user_id, _func.count(ActivityLog.id))
        .filter(ActivityLog.event_type == "login", ActivityLog.created_at >= window_start)
        .group_by(ActivityLog.user_id)
        .all()
    )
    page_view_counts = dict(
        db.query(ActivityLog.user_id, _func.count(ActivityLog.id))
        .filter(ActivityLog.event_type == "page_view", ActivityLog.created_at >= window_start)
        .group_by(ActivityLog.user_id)
        .all()
    )
    last_activity = dict(
        db.query(ActivityLog.user_id, _func.max(ActivityLog.created_at))
        .filter(ActivityLog.user_id.isnot(None))
        .group_by(ActivityLog.user_id)
        .all()
    )

    per_user = []
    for u in all_users:
        last_act = last_activity.get(u.id)
        per_user.append({
            "user_id": u.id,
            "username": u.username,
            "role": u.role,
            "active": u.active,
            "last_login": u.last_login.isoformat() if u.last_login else None,
            "login_count": login_counts.get(u.id, 0),
            "page_view_count": page_view_counts.get(u.id, 0),
            "last_activity": last_act.isoformat() if last_act else None,
            "online_now": bool(last_act and last_act >= online_cutoff),
        })
    per_user.sort(key=lambda r: r["last_activity"] or "", reverse=True)

    # Daily login counts for the window, zero-filled for days with no logins
    # (a sparse GROUP BY result would otherwise leave gaps in the chart).
    raw_daily = dict(
        db.query(
            _func.date(ActivityLog.created_at), _func.count(ActivityLog.id)
        )
        .filter(ActivityLog.event_type == "login", ActivityLog.created_at >= window_start)
        .group_by(_func.date(ActivityLog.created_at))
        .all()
    )
    daily_logins = []
    for i in range(days - 1, -1, -1):
        d = (datetime.utcnow() - timedelta(days=i)).date()
        daily_logins.append({"date": d.isoformat(), "count": raw_daily.get(d.isoformat(), 0)})

    top_pages = (
        db.query(ActivityLog.path, _func.count(ActivityLog.id).label("n"))
        .filter(ActivityLog.event_type == "page_view", ActivityLog.created_at >= window_start, ActivityLog.path.isnot(None))
        .group_by(ActivityLog.path)
        .order_by(_func.count(ActivityLog.id).desc())
        .limit(10)
        .all()
    )

    recent_events = (
        db.query(ActivityLog)
        .order_by(ActivityLog.created_at.desc())
        .limit(20)
        .all()
    )

    return {
        "window_days": days,
        "totals": {
            "logins": sum(login_counts.values()),
            "page_views": sum(page_view_counts.values()),
            "failed_logins": db.query(ActivityLog).filter(
                ActivityLog.event_type == "login_failed", ActivityLog.created_at >= window_start
            ).count(),
            "online_now": sum(1 for r in per_user if r["online_now"]),
            "total_users": len(all_users),
        },
        "per_user": per_user,
        "daily_logins": daily_logins,
        "top_pages": [{"path": p, "count": n} for p, n in top_pages],
        "recent_events": [
            {
                "id": e.id, "username": e.username, "event_type": e.event_type,
                "path": e.path, "ip_address": e.ip_address,
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in recent_events
        ],
    }


# ── Account deletion (App Store guideline 5.1.1(v)) ─────────────────────────
class DeleteAccountRequest(BaseModel):
    password: str


def purge_local_user(db, user) -> None:
    """Remove one person's rows from a location database: push registrations,
    notifications inbox, activity log, watched birds, the notes they wrote,
    and the user row.
    Recordings and detections belong to the site and stay."""
    from ..models import ActivityLog, ApnsDeviceToken, BirdWatch, Comment, InboxNotification, PushSubscription
    for model in (PushSubscription, ApnsDeviceToken, InboxNotification, ActivityLog, BirdWatch):
        db.query(model).filter(model.user_id == user.id).delete(synchronize_session=False)
    db.query(Comment).filter(Comment.author == user.username).delete(synchronize_session=False)
    db.delete(user)
    db.commit()


@router.post("/me/delete", status_code=200)
def delete_my_account(body: DeleteAccountRequest, token: str = Depends(oauth2_scheme)):
    """Permanently delete the signed-in account everywhere: the sign-in
    identity, every location membership, and the person's rows in each
    location database. Refused for the only admin of a location that has
    other members, and for the only global admin."""
    from sqlalchemy.orm import sessionmaker
    from ..instance_registry import get_engine_for_instance
    from ..registry_db import RegistrySessionLocal
    from ..registry_models import GlobalUser, Instance, Membership

    payload = verify_token(token) if token else None
    if not payload:
        raise HTTPException(401, "Not authenticated")
    from ..services.demo import DEMO_USER
    if payload.get("scope") == "demo" or payload.get("sub") == DEMO_USER:
        raise HTTPException(403, "The demo account can't be deleted.")
    reg_db = RegistrySessionLocal()
    try:
        g = reg_db.query(GlobalUser).filter(GlobalUser.username == payload.get("sub")).first()
        if not g:
            raise HTTPException(401, "Not authenticated")
        if not _get_crypt().verify(body.password, g.hashed_pw):
            raise HTTPException(403, "Wrong password")
        if g.is_global_admin and reg_db.query(GlobalUser).filter(
                GlobalUser.is_global_admin == True, GlobalUser.id != g.id).count() == 0:  # noqa: E712
            raise HTTPException(409, "You're the only server administrator. Make someone else one before deleting your account.")
        memberships = reg_db.query(Membership).filter(Membership.user_id == g.id).all()
        for m in memberships:
            if m.role != "admin":
                continue
            others = reg_db.query(Membership).filter(Membership.instance_id == m.instance_id, Membership.user_id != g.id)
            if others.count() and not others.filter(Membership.role == "admin").count():
                inst = reg_db.query(Instance).filter(Instance.id == m.instance_id).first()
                raise HTTPException(409, f"You're the only admin of {inst.name if inst else 'a location'}. Make someone else an admin there first.")
        for m in memberships:
            inst = reg_db.query(Instance).filter(Instance.id == m.instance_id).first()
            if not inst:
                continue
            inst_db = sessionmaker(bind=get_engine_for_instance(inst.db_filename))()
            try:
                local = inst_db.query(User).filter(User.username == g.username).first()
                if local:
                    purge_local_user(inst_db, local)
            finally:
                inst_db.close()
        username = g.username
        reg_db.delete(g)            # memberships cascade
        reg_db.commit()
        logger.info("Account deleted by its owner: %s", username)
        return {"deleted": True}
    finally:
        reg_db.close()


# ── Password reset links (made by a global admin, services/password_reset.py) ──

_resets_by_ip = defaultdict(list)
RESET_IP_MAX = 20           # reset-page requests per address per hour


def _check_reset_rate(request) -> None:
    ip = client_address(request)
    now = time.time()
    recent = [t for t in _resets_by_ip[ip] if now - t < 3600]
    if len(recent) >= RESET_IP_MAX:
        _resets_by_ip[ip] = recent
        from ..security import note
        note("reset_limited", ip)
        raise HTTPException(status_code=429, detail="Too many tries from this address. Try again in an hour.")
    recent.append(now)
    _resets_by_ip[ip] = recent


class PasswordResetIn(BaseModel):
    token: str
    password: str


def _reset_registry():
    try:
        from ..registry_db import RegistrySessionLocal
        return RegistrySessionLocal()
    except ImportError:
        raise HTTPException(404, "Not available on this server")


@router.get("/reset-password")
def reset_password_check(token: str, request: Request):
    """Whether a reset link still works, and whose it is."""
    _check_reset_rate(request)
    from ..services import password_reset
    reg = _reset_registry()
    try:
        u = password_reset.check_token(reg, token)
        if not u:
            raise HTTPException(410, "This link has expired or was already used. Ask for a new one.")
        return {"username": u.username, "min_length": password_reset.MIN_LENGTH}
    finally:
        reg.close()


@router.post("/reset-password")
def reset_password(body: PasswordResetIn, request: Request):
    """Sets a new password from a reset link. The link stops working once used."""
    _check_reset_rate(request)
    from ..services import password_reset
    if len(body.password or "") < password_reset.MIN_LENGTH:
        raise HTTPException(400, f"Password must be at least {password_reset.MIN_LENGTH} characters")
    reg = _reset_registry()
    try:
        u = password_reset.check_token(reg, body.token)
        if not u:
            raise HTTPException(410, "This link has expired or was already used. Ask for a new one.")
        password_reset.set_password(reg, u, body.password)
        logger.info("Password reset by link for %s", u.username)
        return {"ok": True, "username": u.username}
    finally:
        reg.close()
