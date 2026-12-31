"""
Stations: find a Raspberry Pi on this network and set it up, and update or
roll back the ones that are running.

  GET  /stations/network            may this server look for Pis on its own network?
  GET  /stations/find               Pis on this network
  POST /stations/install            sign in to one and install Chirp
  GET  /stations/install/{job}      how that's going
  POST /stations/{id}/find          Pis on that station's network
  POST /stations/{id}/install       set one of them up, through that station
  GET  /stations/tasks/{task}       how either is going
  POST /devices/{id}/task/{task}    the station's answer, with its own key
  GET  /stations/updates            per station: version, what's available, status
  POST /stations/{id}/update        install a version (newest by default; an older one rolls back)
  PUT  /stations/{id}/auto-update   on or off
  POST /stations/{id}/update-command   one command, for stations the server can't sign in to
  GET  /stations/{id}/tailnet       is it on Tailscale, and could it be?
  POST /stations/{id}/tailnet       connect it
  GET  /devices/{id}/package/{v}    the package itself, with the station's own key
"""
import ipaddress
import logging
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import AppSettings, Device
from ..services import station_helper, station_install, station_setup, station_updates, tailnet
from .auth import get_current_user, who_is

logger = logging.getLogger("chirp.stations")
router = APIRouter()


def _admin(request: Request, user) -> None:
    if not who_is(request, user)[1]:
        raise HTTPException(403, "Only an admin can do that.")


def _runs_the_server(request: Request) -> bool:
    """On a server shared by several sites, only its global admins may reach
    into the network it sits on; that network isn't the other sites'."""
    from ..services.detection_outputs import shared_server
    if not shared_server():
        return True
    from .auth import verify_token
    auth = request.headers.get("Authorization", "")
    claims = (verify_token(auth[7:]) if auth.startswith("Bearer ") else None) or {}
    if claims.get("scope") or not claims.get("global_user_id"):
        return False
    try:
        from ..registry_db import RegistrySessionLocal
        from ..registry_models import GlobalUser
        with RegistrySessionLocal() as r:
            u = r.query(GlobalUser).filter(GlobalUser.id == claims["global_user_id"]).first()
            return bool(u and u.active and u.is_global_admin)
    except Exception:  # noqa: BLE001
        return False


def may_use_network(request: Request, user=Depends(get_current_user)) -> None:
    """For anything that scans or signs in to the server's own network."""
    _admin(request, user)
    if not _runs_the_server(request):
        raise HTTPException(403, "This server is shared, so it can't reach your home network. Use the setup card or the one-line command instead.")


def _private(host: str) -> str:
    try:
        ip = ipaddress.ip_address(host.strip())
    except ValueError:
        raise HTTPException(400, "Enter the Pi's IP address, such as 192.168.1.50.")
    if ip.version != 4 or not (ip.is_private or ip in ipaddress.ip_network("100.64.0.0/10")) or ip.is_loopback or ip.is_link_local:
        raise HTTPException(400, "That isn't an address on a home network.")
    return str(ip)


@router.get("/stations/network")
def network(request: Request, db: Session = Depends(get_db), user=Depends(get_current_user)):
    admin = who_is(request, user)[1]
    helpers = [{"id": d.id, "name": d.name} for d in db.query(Device).order_by(Device.name).all() if station_helper.can_help(d)] if admin else []
    return {"available": admin and _runs_the_server(request), "helpers": helpers}


@router.get("/stations/find")
def find(db: Session = Depends(get_db), _=Depends(may_use_network)):
    from .devices import discover_devices
    mine = {d.ip_address: d.name for d in db.query(Device).filter(Device.ip_address.isnot(None)).all()}
    out = []
    for d in discover_devices(timeout=6.0, db=db):
        if d.ip.startswith("127."):
            continue
        out.append({"ip": d.ip, "hostname": d.hostname, "ssh": d.ssh_available, "chirp": d.chirp_device, "sure": d.sure, "station": mine.get(d.ip)})
    return sorted(out, key=lambda x: (bool(x["station"]), not x["sure"], x["chirp"], not x["ssh"], x["ip"]))


class InstallIn(BaseModel):
    ip: str
    username: str
    password: str
    name: Optional[str] = None
    server_url: Optional[str] = None


@router.post("/stations/install", status_code=202)
def install(body: InstallIn, request: Request, db: Session = Depends(get_db), _=Depends(may_use_network)):
    from .station_setup import _origin
    host = _private(body.ip)
    if not body.username.strip() or not body.password or "\n" in body.password:
        raise HTTPException(400, "Enter the username and password you set for the Pi.")
    server = _origin(request, body.server_url)
    try:   # sign in first, so a typo doesn't leave an unused key behind
        station_install.connect(host, body.username.strip(), body.password).close()
        entry = station_setup.create(db, body.name or "Station")
        if tailnet.automatic():   # may_use_network: whoever runs this server
            tailnet.want(db, entry["id"])
        job = station_install.start(host, body.username.strip(), body.password, station_setup.script(server, entry))
    except HTTPException:
        raise
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, station_install.why(e))
    return {**job, "key_id": entry["id"], "name": entry["name"]}


@router.get("/stations/install/{job}")
def install_status(job: str, _=Depends(may_use_network)):
    j = station_install.get(job)
    if not j:
        raise HTTPException(404, "That setup isn't being followed any more. If it finished, the station is in the list.")
    return j


# ── Through a station that's on the same network ─────────────────────────────
def _helper(db, device_id: str) -> Device:
    d = _device(db, device_id)
    if not station_helper.can_help(d):
        raise HTTPException(409, f"{d.name} can't do this right now. It has to be online and on version {station_helper.FIRST_HELPING} or newer.")
    busy = station_helper.installing(d.id)
    if busy:
        raise HTTPException(409, f"{d.name} is still setting up {busy['name']}. Try again when that's done.")
    return d


@router.post("/stations/{device_id}/find", status_code=202)
def find_through(device_id: str, request: Request, db: Session = Depends(get_db), user=Depends(get_current_user)):
    _admin(request, user)
    return station_helper.public(station_helper.find(_helper(db, device_id)))


class InstallThroughIn(BaseModel):
    ip: str
    username: str
    secret: str            # the password, encrypted in the browser for that station
    name: Optional[str] = None
    server_url: Optional[str] = None


@router.post("/stations/{device_id}/install", status_code=202)
def install_through(device_id: str, body: InstallThroughIn, request: Request, db: Session = Depends(get_db), user=Depends(get_current_user)):
    _admin(request, user)
    from .station_setup import _origin
    d, host = _helper(db, device_id), _private(body.ip)
    if not body.username.strip() or not 300 < len(body.secret) < 800:
        raise HTTPException(400, "Enter the username and password you set for the Pi.")
    server = _origin(request, body.server_url)
    entry = station_setup.create(db, body.name or "Station")
    if _runs_the_server(request) and tailnet.automatic():
        tailnet.want(db, entry["id"])
    return station_helper.public(station_helper.install(d, host, body.username.strip(), body.secret, station_setup.script(server, entry), entry))


@router.get("/stations/tasks/{task_id}")
def task_status(task_id: str, request: Request, db: Session = Depends(get_db), user=Depends(get_current_user)):
    _admin(request, user)
    t = station_helper.get(task_id)
    if not t or not db.query(Device.id).filter(Device.id == t["device_id"]).first():
        raise HTTPException(404, "That setup isn't being followed any more. If it finished, the station is in the list.")
    out = station_helper.public(t)
    if t["kind"] == "find":
        mine = {d.ip_address: d.name for d in db.query(Device).filter(Device.ip_address.isnot(None)).all()}
        out["found"] = sorted(({**f, "chirp": False, "station": mine.get(f["ip"])} for f in t["found"]),
                              key=lambda x: (bool(x["station"]), not x["sure"], not x["ssh"], ipaddress.ip_address(x["ip"]) if _is_ip(x["ip"]) else ipaddress.ip_address("0.0.0.0")))
    return out


def _is_ip(v: str) -> bool:
    try:
        return ipaddress.ip_address(v).version == 4
    except ValueError:
        return False


@router.post("/devices/{device_id}/task/{task_id}")
def task_answer(device_id: str, task_id: str, body: dict, db: Session = Depends(get_db), x_api_key: Optional[str] = Header(None, alias="X-API-Key")):
    from .devices import _get_device_auth
    if not x_api_key:
        raise HTTPException(401, "Missing X-API-Key")
    _get_device_auth(device_id, db, x_api_key)
    t = station_helper.get(task_id)
    if not t or t["device_id"] != device_id:
        raise HTTPException(404, "No such task.")
    station_helper.answer(t, body)
    if t["kind"] == "install" and t["state"] == "failed" and not t["started"]:
        station_setup.forget(db, t["key_id"])   # nothing was installed with it
    return {"ok": True}


# ── Updates ──────────────────────────────────────────────────────────────────
def _device(db, device_id: str) -> Device:
    d = db.query(Device).filter(Device.id == device_id).first()
    if not d or not station_updates.is_station(d):
        raise HTTPException(404, "That isn't a station Chirp can update.")
    return d


@router.get("/stations/updates")
def updates(db: Session = Depends(get_db), user=Depends(get_current_user)):
    out = {d.id: station_updates.summary(d) for d in db.query(Device).all()}
    return {"versions": [{k: v for k, v in e.items() if k in ("version", "date", "title", "notes")} for e in station_updates.versions()],
            "stations": {k: v for k, v in out.items() if v}}


class UpdateIn(BaseModel):
    version: Optional[str] = None
    server_url: Optional[str] = None


@router.post("/stations/{device_id}/update")
def update(device_id: str, body: UpdateIn, request: Request, db: Session = Depends(get_db), user=Depends(get_current_user)):
    _admin(request, user)
    d = _device(db, device_id)
    version = body.version or station_updates.latest()
    entry = station_updates.find(version)
    if not entry:
        raise HTTPException(404, "This server doesn't have that version.")
    if version == d.device_version:
        raise HTTPException(400, f"{d.name} is already on {version}.")
    if station_updates.key(version) < station_updates.key(d.device_version):
        d.auto_update = False   # or it would go straight back to the newest
    if station_updates.can_self_update(d):
        d.update_target, d.update_retry = version, True
        db.commit()
        return {"how": "check-in", "message": f"{d.name} picks this up at its next check-in, within a minute."}
    # Before 1.5.0: this server signs in and does it, where it can.
    from ..services import device_net
    from .station_setup import _origin
    host, key = device_net.device_address(d), _key(db, d)
    on_tailnet = bool(host) and device_net.is_tailnet(host)
    if not host or not key or not d.ssh_username or not (on_tailnet or _runs_the_server(request)):
        raise HTTPException(409, "This station is too old to update itself. Run the one-line command on it once; after that, updates come from here.")
    try:
        station_install.update_over_ssh(host, d.ssh_username, d.ssh_password, _origin(request, body.server_url), key, d.id, entry)
    except ValueError as e:
        raise HTTPException(409, f"{e} You can run the one-line command on the station instead.")
    d.update_status = {"state": "restarting", "from": d.device_version, "to": version}
    db.commit()
    return {"how": "ssh", "message": f"{d.name} is restarting on {version}."}


def _key(db, d: Device) -> Optional[str]:
    s = db.query(AppSettings).first()
    return next((k.get("key") for k in (s.device_api_keys or []) if k.get("id") == d.api_key_id), None) if s else None


class AutoIn(BaseModel):
    enabled: bool


@router.put("/stations/{device_id}/auto-update")
def auto_update(device_id: str, body: AutoIn, request: Request, db: Session = Depends(get_db), user=Depends(get_current_user)):
    _admin(request, user)
    d = _device(db, device_id)
    d.auto_update = body.enabled
    db.commit()
    return {"id": d.id, "auto": bool(d.auto_update)}


@router.post("/stations/{device_id}/update-command")
def update_command(device_id: str, body: UpdateIn, request: Request, db: Session = Depends(get_db), user=Depends(get_current_user)):
    _admin(request, user)
    from .station_setup import _origin
    d = _device(db, device_id)
    entry = station_setup.renew(db, d.api_key_id)
    if not entry:
        raise HTTPException(409, "This station's key was removed. Add it again as a new station.")
    server = _origin(request, body.server_url)
    return {"command": f"curl -fsSL {server}/install/{entry['setup_code']} | bash", "expires_at": entry["setup_expires"] + "Z"}


# ── Tailscale ────────────────────────────────────────────────────────────────
@router.get("/stations/{device_id}/tailnet")
def tailnet_status(device_id: str, request: Request, db: Session = Depends(get_db), user=Depends(get_current_user)):
    _admin(request, user)
    return {**tailnet.status(_device(db, device_id)), "automatic": _runs_the_server(request) and tailnet.automatic()}


class TailnetIn(BaseModel):
    auth_key: Optional[str] = None       # none: this server makes one
    login_server: Optional[str] = None   # none: tailscale.com


@router.post("/stations/{device_id}/tailnet", status_code=202)
def tailnet_join(device_id: str, body: TailnetIn, request: Request, db: Session = Depends(get_db), user=Depends(get_current_user)):
    _admin(request, user)
    d = _device(db, device_id)
    if not tailnet.can_join(d):
        raise HTTPException(409, f"Update {d.name} to {tailnet.FIRST_JOINING} or newer first.")
    d.tailscale_ip = None                # it reports the new one
    db.commit()
    key = (body.auth_key or "").strip()
    if key:
        where = (body.login_server or "").strip().rstrip("/")
        if where and not where.startswith(("https://", "http://")):
            raise HTTPException(400, "The Headscale address starts with https://")
        if len(key) > 300 or any(c.isspace() for c in key):
            raise HTTPException(400, "That doesn't look like an auth key.")
        tailnet.offer(d.id, key, where)
    elif _runs_the_server(request) and tailnet.automatic():
        tailnet.want(db, d.api_key_id)
        tailnet.ask_again(d.id)
    else:
        raise HTTPException(400, "Paste an auth key from your Tailscale or Headscale admin page.")
    return tailnet.status(d)


@router.get("/devices/{device_id}/package/{version}")
def package(device_id: str, version: str, db: Session = Depends(get_db), x_api_key: Optional[str] = Header(None, alias="X-API-Key")):
    from .devices import _get_device_auth
    if not x_api_key:
        raise HTTPException(401, "Missing X-API-Key")
    _get_device_auth(device_id, db, x_api_key)
    entry = station_updates.find(version)
    if not entry:
        raise HTTPException(404, "This server doesn't have that version.")
    return FileResponse(entry["path"], media_type="application/gzip", filename=entry["file"])
