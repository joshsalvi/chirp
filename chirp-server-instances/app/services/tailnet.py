"""
Connecting a station to a Tailscale network from the Devices page.

The station's check-in reply carries {"tailnet": {"login_server",
"auth_key"}}; chirp-device/chirp/tailscale_manager.py joins with it and the
station's address comes back with a later check-in.

Two ways to get the key:
  automatic   a server running the bundled Headscale makes a key that works
              once, for an hour. Everyone on that network can reach everyone
              else on it, so it's only for whoever runs the server, never for
              other people's sites on a shared one.
  pasted      an admin's own auth key, for Tailscale or their own Headscale.

Pasted keys and "waiting" states live in memory for a few minutes. A station
that should join automatically has "tailnet": true on its key's entry.
"""
import threading
import time
from typing import Optional

from . import station_updates

FIRST_JOINING = "1.6.2"
KEEP_SECONDS = 15 * 60
AGAIN_SECONDS = 10 * 60      # between automatic keys for one station

_offers: dict = {}           # device id -> {"login_server", "auth_key", "at"}
_made: dict = {}             # device id -> when it last got an automatic key
_errors: dict = {}           # device id -> what the station said
_lock = threading.Lock()


def can_join(device) -> bool:
    return (station_updates.is_station(device)
            and station_updates.key(device.device_version) >= station_updates.key(FIRST_JOINING))


def automatic() -> bool:
    """Is there a bundled Headscale this server can ask for keys?"""
    try:
        from .headscale_admin_client import can_make_keys
    except ImportError:
        return False
    return can_make_keys()


def offer(device_id: str, auth_key: str, login_server: str = "") -> None:
    with _lock:
        _offers[device_id] = {"auth_key": auth_key, "login_server": login_server, "at": time.time()}
        _errors.pop(device_id, None)


def want(db, key_id: str) -> None:
    from ..models import AppSettings
    s = db.query(AppSettings).first()
    if s:
        s.device_api_keys = [{**k, "tailnet": True} if k.get("id") == key_id else k for k in s.device_api_keys or []]
        db.commit()


def ask_again(device_id: str) -> None:
    _made.pop(device_id, None)
    _errors.pop(device_id, None)


def for_station(device, db, error: Optional[str]) -> Optional[dict]:
    """What the check-in reply carries, if anything."""
    if error:
        _errors[device.id] = str(error)[:200]
    if device.tailscale_ip or not can_join(device):
        return None
    now = time.time()
    with _lock:
        o = _offers.pop(device.id, None)
    if o and now - o["at"] < KEEP_SECONDS:
        return {"auth_key": o["auth_key"], "login_server": o["login_server"]}
    if now - _made.get(device.id, 0) < AGAIN_SECONDS:
        return None
    from ..models import AppSettings
    s = db.query(AppSettings).first()
    entry = next((k for k in (s.device_api_keys or []) if k.get("id") == device.api_key_id), None) if s else None
    if not (entry or {}).get("tailnet") or not automatic():
        return None
    _made[device.id] = now
    from .headscale_admin_client import make_key
    k = make_key()
    if "error" in k:
        _errors[device.id] = k["error"]
        return None
    return k


def status(device) -> dict:
    waiting = not device.tailscale_ip and (device.id in _offers or time.time() - _made.get(device.id, 0) < 180)
    return {"ip": device.tailscale_ip, "can_join": can_join(device), "waiting": waiting and device.id not in _errors,
            "error": None if device.tailscale_ip else _errors.get(device.id)}
