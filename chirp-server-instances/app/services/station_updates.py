"""
Updates for stations (chirp-device), handed out by this server.

Packages ship with the server in app/firmware (scripts/build-station-package.py)
and are copied to the data folder, so older versions stay available for
rolling back after the server itself is updated.

A station asks nothing extra: the reply to its regular check-in names the
version it should have (`offer`), and it downloads that with its own key.
Stations from before 1.5.0 can't do that yet; api/stations.py updates those
over SSH or with one pasted command.
"""
import json
import logging
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional

logger = logging.getLogger("chirp.station_updates")

BUNDLED = Path(__file__).resolve().parents[1] / "firmware"
FIRST_SELF_UPDATING = "1.5.0"
KEEP = 6
QUIET_HOURS = range(12, 16)   # auto-updates restart the station; early afternoon is the quietest time for birds


def key(version: Optional[str]) -> tuple:
    try:
        return tuple(int(x) for x in str(version).split("."))
    except ValueError:
        return (0,)


def _folder() -> Path:
    from ..config import settings
    return Path(getattr(settings, "data_dir", None) or os.environ.get("CHIRP_DATA_DIR") or "/app/data") / "firmware"


def _index(folder: Path) -> list:
    try:
        return [e for e in json.loads((folder / "index.json").read_text()) if (folder / e["file"]).exists()]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def versions() -> list:
    """Every version this server can hand out, newest first."""
    out = {e["version"]: {**e, "path": str(f / e["file"])} for f in (_folder(), BUNDLED) for e in _index(f)}
    return sorted(out.values(), key=lambda e: key(e["version"]), reverse=True)


def keep_copies() -> None:
    """At startup: copy new bundled packages to the data folder and drop the oldest."""
    dest = _folder()
    try:
        dest.mkdir(parents=True, exist_ok=True)
        have = {e["version"]: e for e in _index(dest)}
        for e in _index(BUNDLED):
            shutil.copy2(BUNDLED / e["file"], dest / e["file"])
            have[e["version"]] = e
        keep = sorted(have, key=key, reverse=True)[:KEEP]
        (dest / "index.json").write_text(json.dumps([have[v] for v in keep], indent=1, ensure_ascii=False))
        for p in dest.glob("*.tar.gz"):
            if p.name not in {have[v]["file"] for v in keep}:
                p.unlink()
    except OSError as e:
        logger.warning("Couldn't keep station packages in %s: %s", dest, e)


def find(version: Optional[str]) -> Optional[dict]:
    return next((e for e in versions() if e["version"] == version), None)


def latest() -> Optional[str]:
    v = versions()
    return v[0]["version"] if v else None


def is_station(device) -> bool:
    """A Pi running chirp-device: not a feeder, a Haikubox, a bridge camera or an imported source."""
    return bool(device.api_key_id and len(key(device.device_version)) == 3 and not device.source_status
                and "raspberry" in (device.platform or "").lower())


def can_self_update(device) -> bool:
    return key(device.device_version) >= key(FIRST_SELF_UPDATING)


def offer(device, tz_name: Optional[str], now: Optional[datetime] = None) -> Optional[dict]:
    """What the check-in reply should tell this station to install, if anything."""
    if not is_station(device) or not can_self_update(device):
        return None
    status = device.update_status or {}
    target, retry = device.update_target, False

    def gave_up(v):
        return status.get("to") == v and status.get("state") in ("failed", "rolled_back")

    if target and target == device.device_version:
        device.update_target = target = None
    if target:
        if gave_up(target) and not device.update_retry:
            device.update_target = None
            return None
        retry, device.update_retry = bool(device.update_retry), False
    elif device.auto_update:
        newest = latest()
        if not newest or key(newest) <= key(device.device_version) or gave_up(newest):
            return None
        from zoneinfo import ZoneInfo
        now = now or datetime.now(ZoneInfo("UTC"))
        try:
            now = now.astimezone(ZoneInfo(tz_name or "UTC"))
        except Exception:  # noqa: BLE001  unknown time zone: UTC will do
            pass
        if now.hour not in QUIET_HOURS:
            return None
        target = newest
    entry = find(target)
    if not entry:
        return None
    return {"version": target, "sha256": entry["sha256"], "size": entry["size"], **({"retry": True} if retry else {})}


def summary(device) -> Optional[dict]:
    """For the Devices page."""
    if not is_station(device):
        return None
    current, newest = device.device_version, latest()
    status = {k: v for k, v in (device.update_status or {}).items() if k != "kept"}
    return {
        "current": current,
        "latest": newest,
        "available": bool(newest and key(newest) > key(current)),
        "auto": bool(device.auto_update),
        "waiting_for": device.update_target,
        "status": status if status.get("state") not in (None, "ok") else None,
        "self_updating": can_self_update(device),
        "older": [e["version"] for e in versions() if key(FIRST_SELF_UPDATING) <= key(e["version"]) < key(current)],
    }
