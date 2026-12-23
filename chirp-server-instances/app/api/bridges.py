"""
Chirp Network Bridge pairing (chirp-bridge's web page).

An admin makes a one-time code in Chirp (Devices → Add a station → Network
bridge). The bridge trades it for a bridge key, then adds and removes its own
cameras: each camera gets an ordinary camera key and pairs as before. Camera
addresses and passwords stay on the bridge; Chirp sees names and status only.

  POST   /api/v1/devices/bridge-code      admin: one-time code (15 min)
  POST   /api/v1/bridge/claim             public: code → bridge key (once)
  GET    /api/v1/bridge/me                bridge key: its cameras
  POST   /api/v1/bridge/heartbeat         bridge key: page address, version
  POST   /api/v1/bridge/cameras           bridge key: new camera key
  PATCH  /api/v1/bridge/cameras/{key_id}  bridge key: rename
  DELETE /api/v1/bridge/cameras/{key_id}  bridge key: remove camera from Chirp

The bridge key is a device_api_keys entry with kind "bridge", so a multi-site
server finds the site from it like any device key; it is refused by every
station endpoint (devices._validate_device_key).
"""
import re
import secrets
from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..database import get_db
from ..services import station_setup
from ..services.site_links import new_token, utcnow
from .auth import get_current_user, who_is
from .station_setup import _looks_like_address, _origin

router = APIRouter()
public_router = APIRouter()

CODE_MINUTES = 15
MAX_CAMERAS = 32


def _settings(db):
    from ..models import AppSettings
    s = db.query(AppSettings).first()
    if s is None:
        s = AppSettings(id=1)
        db.add(s)
    return s


def _save_keys(db, keys: list) -> None:
    _settings(db).device_api_keys = keys
    db.commit()


def _bridge(db, key: Optional[str]) -> dict:
    if not key:
        raise HTTPException(401, "Bridge key required")
    for k in _settings(db).device_api_keys or []:
        if k.get("kind") == "bridge" and k.get("key") and secrets.compare_digest(k["key"], key):
            return k
    raise HTTPException(401, "This bridge isn't paired with Chirp any more. Pair it again from its page.")


def _key_from(x_api_key: Optional[str] = Header(None, alias="X-API-Key")) -> Optional[str]:
    return x_api_key


def _clean_url(url) -> Optional[str]:
    """The bridge page's own address, for the Open bridge link: http(s) on the
    local network only, no credentials."""
    if not isinstance(url, str) or len(url) > 120:
        return None
    m = re.match(r"^(https?)://([A-Za-z0-9.\-\[\]:]+)(/[\w./-]*)?$", url.strip())
    return m.group(0).rstrip("/") if m else None


class CodeIn(BaseModel):
    name: Optional[str] = None
    server_url: Optional[str] = None


@router.post("/devices/bridge-code", status_code=201)
def make_bridge_code(body: CodeIn, request: Request, db: Session = Depends(get_db), user=Depends(get_current_user)):
    if not who_is(request, user)[1]:
        raise HTTPException(403, "Only an admin can add a bridge.")
    if _looks_like_address(body.name):
        raise HTTPException(400, "Use a plain name for the bridge.")
    now = utcnow()
    entry = {
        "id": str(__import__("uuid").uuid4()),
        "kind": "bridge",
        "name": station_setup.clean_name(body.name or "Network bridge"),
        "key": "chirpb-" + secrets.token_urlsafe(32),
        "created_at": now.isoformat(),
        "setup_code": new_token(9),
        "setup_expires": (now + timedelta(minutes=CODE_MINUTES)).isoformat(),
    }
    s = _settings(db)
    s.device_api_keys = list(s.device_api_keys or []) + [entry]
    db.commit()
    return {"bridge_id": entry["id"], "name": entry["name"], "code": entry["setup_code"],
            "expires_at": entry["setup_expires"] + "Z", "server": _origin(request, body.server_url)}


class ClaimIn(BaseModel):
    code: str
    url: Optional[str] = None
    version: Optional[str] = None


@public_router.post("/api/v1/bridge/claim")
def claim(body: ClaimIn):
    """Trade a one-time code for the bridge key. The code stops working here."""
    code = (body.code or "").strip()
    with station_setup.open_code(code, kinds=("bridge",)) as (db, entry):
        if entry is None:
            raise HTTPException(404, "That code isn't valid or has expired. Make a new one in Chirp: Devices → Add a station → Camera or network mic.")
        keys = []
        for k in _settings(db).device_api_keys or []:
            if k.get("id") == entry["id"]:
                k = {**k, "setup_code": None, "claimed_at": utcnow().isoformat(),
                     "bridge_url": _clean_url(body.url), "bridge_version": (body.version or "")[:20],
                     "last_seen": utcnow().isoformat()}
            keys.append(k)
        _save_keys(db, keys)
        return {"bridge_id": entry["id"], "name": entry["name"], "key": entry["key"]}


def _cameras(db, bridge_id: str) -> list:
    from ..models import Device
    keys = [k for k in _settings(db).device_api_keys or [] if k.get("bridge_id") == bridge_id]
    devs = {d.api_key_id: d for d in db.query(Device).filter(Device.api_key_id.in_([k["id"] for k in keys])).all()} if keys else {}
    out = []
    for k in keys:
        d = devs.get(k["id"])
        out.append({"key_id": k["id"], "name": k.get("name"), "device_id": d.id if d else None,
                    "status": d.status if d else "waiting"})
    return out


@router.get("/bridge/me")
def me(key: Optional[str] = Depends(_key_from), db: Session = Depends(get_db)):
    b = _bridge(db, key)
    return {"bridge_id": b["id"], "name": b.get("name"), "cameras": _cameras(db, b["id"])}


class BeatIn(BaseModel):
    url: Optional[str] = None
    version: Optional[str] = None


@router.post("/bridge/heartbeat")
def heartbeat(body: BeatIn, key: Optional[str] = Depends(_key_from), db: Session = Depends(get_db)):
    b = _bridge(db, key)
    keys = []
    for k in _settings(db).device_api_keys or []:
        if k.get("id") == b["id"]:
            k = {**k, "last_seen": utcnow().isoformat()}
            if body.version:
                k["bridge_version"] = body.version[:20]
            if body.url is not None:
                k["bridge_url"] = _clean_url(body.url)
        keys.append(k)
    _save_keys(db, keys)
    return {"ok": True}


class CamIn(BaseModel):
    name: Optional[str] = None


@router.post("/bridge/cameras", status_code=201)
def add_camera(body: CamIn, key: Optional[str] = Depends(_key_from), db: Session = Depends(get_db)):
    b = _bridge(db, key)
    if _looks_like_address(body.name):
        raise HTTPException(400, "That looks like a stream address. Use a plain name; the address stays on the bridge.")
    if len(_cameras(db, b["id"])) >= MAX_CAMERAS:
        raise HTTPException(400, f"A bridge can have up to {MAX_CAMERAS} cameras.")
    entry = station_setup.create(db, body.name or "Camera", kind="camera")
    keys = [({**k, "bridge_id": b["id"]} if k.get("id") == entry["id"] else k)
            for k in _settings(db).device_api_keys or []]
    _save_keys(db, keys)
    return {"key_id": entry["id"], "name": entry["name"], "key": entry["key"]}


def _own_camera(db, bridge: dict, key_id: str) -> dict:
    for k in _settings(db).device_api_keys or []:
        if k.get("id") == key_id and k.get("bridge_id") == bridge["id"]:
            return k
    raise HTTPException(404, "No such camera on this bridge")


@router.patch("/bridge/cameras/{key_id}")
def rename_camera(key_id: str, body: CamIn, key: Optional[str] = Depends(_key_from), db: Session = Depends(get_db)):
    from ..models import Device
    b = _bridge(db, key)
    _own_camera(db, b, key_id)
    if _looks_like_address(body.name):
        raise HTTPException(400, "That looks like a stream address. Use a plain name.")
    name = station_setup.clean_name(body.name or "Camera")
    keys = [({**k, "name": name} if k.get("id") == key_id else k) for k in _settings(db).device_api_keys or []]
    for d in db.query(Device).filter(Device.api_key_id == key_id).all():
        d.name = name
    _save_keys(db, keys)
    return {"key_id": key_id, "name": name}


@router.delete("/bridge/cameras/{key_id}", status_code=204)
def remove_camera(key_id: str, key: Optional[str] = Depends(_key_from), db: Session = Depends(get_db)):
    """Revokes the camera's key and removes its station, like Remove in Devices.
    Its recordings stay."""
    from ..models import Device
    b = _bridge(db, key)
    _own_camera(db, b, key_id)
    for d in db.query(Device).filter(Device.api_key_id == key_id).all():
        db.delete(d)
    _save_keys(db, [k for k in _settings(db).device_api_keys or [] if k.get("id") != key_id])


def bridge_links(db) -> dict:
    """camera key id → {name, url} of its bridge, for the Devices page."""
    keys = _settings(db).device_api_keys or []
    bridges = {k["id"]: k for k in keys if k.get("kind") == "bridge"}
    out = {}
    for k in keys:
        b = bridges.get(k.get("bridge_id"))
        if b:
            out[k["id"]] = {"bridge_name": b.get("name"), "bridge_url": b.get("bridge_url")}
    return out


@router.get("/bridges")
def list_bridges(request: Request, db: Session = Depends(get_db), user=Depends(get_current_user)):
    """Bridges on this site for the Devices page (admins)."""
    if not who_is(request, user)[1]:
        raise HTTPException(403, "Admins only")
    keys = _settings(db).device_api_keys or []
    # Codes that expired unused leave nothing behind.
    stale = {k["id"] for k in keys if k.get("kind") == "bridge" and not k.get("claimed_at")
             and not station_setup._live(k)}
    if stale:
        keys = [k for k in keys if k.get("id") not in stale]
        _save_keys(db, keys)
    out = []
    for b in (k for k in keys if k.get("kind") == "bridge"):
        out.append({"id": b["id"], "name": b.get("name"), "url": b.get("bridge_url"),
                    "version": b.get("bridge_version"), "last_seen": b.get("last_seen"),
                    "paired": bool(b.get("claimed_at")),
                    "cameras": sum(1 for k in keys if k.get("bridge_id") == b["id"])})
    return out


@router.delete("/bridges/{bridge_id}", status_code=204)
def remove_bridge(bridge_id: str, request: Request, db: Session = Depends(get_db), user=Depends(get_current_user)):
    """Unpairs the bridge: it can no longer add or remove cameras. Cameras it
    already added keep their own keys and keep sending until removed."""
    if not who_is(request, user)[1]:
        raise HTTPException(403, "Admins only")
    keys = _settings(db).device_api_keys or []
    if not any(k.get("id") == bridge_id and k.get("kind") == "bridge" for k in keys):
        raise HTTPException(404, "No such bridge")
    _save_keys(db, [k for k in keys if k.get("id") != bridge_id])
