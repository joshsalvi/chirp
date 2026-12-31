"""
Station setup codes (services/station_setup.py).

  POST /api/v1/devices/setup-code   admin: new key + code + the one-line command
  POST /api/v1/devices/camera-key   admin: new key for a Chirp Network Bridge camera
  GET  /install/{code}              public: the setup script for that code
  GET  /install/{code}/package      public: the station software, while the code works
"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..database import get_db
from ..services import station_setup
from .auth import get_current_user, who_is

router = APIRouter()
public_router = APIRouter()


class SetupIn(BaseModel):
    name: Optional[str] = None
    server_url: Optional[str] = None


def _origin(request: Request, given: Optional[str]) -> str:
    """The address the Pi should use: what the app sent when it's a web
    address, else this request's own host (behind the proxy's headers)."""
    if given and given.startswith(("http://", "https://")) and len(given) < 200:
        return given.rstrip("/")
    proto = request.headers.get("x-forwarded-proto") or request.url.scheme
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc
    return f"{proto.split(',')[0].strip()}://{host.split(',')[0].strip()}"


@router.post("/devices/setup-code", status_code=201)
def make_setup_code(body: SetupIn, request: Request, db: Session = Depends(get_db), user=Depends(get_current_user)):
    if not who_is(request, user)[1]:
        raise HTTPException(403, "Only an admin can add a station.")
    server = _origin(request, body.server_url)
    entry = station_setup.create(db, body.name or "Station")
    from ..services import tailnet
    from .stations import _runs_the_server
    if _runs_the_server(request) and tailnet.automatic():
        tailnet.want(db, entry["id"])
    return {
        "key_id": entry["id"],
        "name": entry["name"],
        "code": entry["setup_code"],
        "expires_at": entry["setup_expires"] + "Z",
        "server": server,
        "command": f"curl -fsSL {server}/install/{entry['setup_code']} | bash",
    }


def _looks_like_address(name) -> bool:
    """A camera address (with its password) pasted as the name would be stored here."""
    import re
    return bool(name) and bool(re.search(r"://|^\s*rtsps?:|^\s*\S+:\S+@", name, re.I))


@router.post("/devices/camera-key", status_code=201)
def make_camera_key(body: SetupIn, request: Request, db: Session = Depends(get_db), user=Depends(get_current_user)):
    """A station key for one camera on the Chirp Network Bridge. The key goes
    straight into the bridge's settings (no install script), so it's shown
    once here; the camera's own address never reaches the server."""
    if not who_is(request, user)[1]:
        raise HTTPException(403, "Only an admin can add a station.")
    if _looks_like_address(body.name):
        raise HTTPException(400, "That looks like a stream address. Use a plain name; the address stays on your network.")
    server = _origin(request, body.server_url)
    entry = station_setup.create(db, body.name or "Camera", kind="camera")
    return {"key_id": entry["id"], "name": entry["name"], "server": server, "key": entry["key"]}


@public_router.get("/install/{code}", response_class=PlainTextResponse)
def install_script(code: str, request: Request):
    with station_setup.open_code(code) as (db, entry):
        if entry is None:
            body = ("#!/usr/bin/env bash\n"
                    "echo 'This setup code has expired or was never made. In Chirp, open Devices → Add a station for a new one.' >&2\n"
                    "exit 1\n")
            return PlainTextResponse(body, status_code=410, headers={"Cache-Control": "no-store"})
        server = _origin(request, None)
        try:
            text = station_setup.script(server, entry)
        except ValueError:
            raise HTTPException(400, "This server's address can't be used in a setup script.")
        station_setup.mark_fetched(db, entry["id"])
    return PlainTextResponse(text, headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex",
                                            "Content-Type": "text/x-shellscript; charset=utf-8"})


@public_router.get("/install/{code}/package")
def install_package(code: str):
    from ..services import station_updates
    with station_setup.open_code(code) as (db, entry):
        if entry is None:
            raise HTTPException(410, "This setup code has expired.")
    entry = station_updates.find(station_updates.latest())
    if not entry:
        raise HTTPException(404, "This server has no station software to give out.")
    return FileResponse(entry["path"], media_type="application/gzip", filename=entry["file"], headers={"Cache-Control": "no-store"})
