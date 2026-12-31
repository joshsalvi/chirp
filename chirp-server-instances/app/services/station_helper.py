"""
Setting up a new Raspberry Pi through a station that's already on the same
network (Devices, Add a station), for networks this server can't reach.

The station's check-in reply carries the task; the station answers at
POST /devices/{id}/task/{task}. chirp-device/chirp/setup_helper.py does the
work there. The new Pi's password arrives here encrypted for that station
(the admin's browser does it), so this server can't read it; the encrypted
copy is dropped as soon as the station has it.

Tasks are short-lived and live in memory.
"""
import threading
import time
import uuid
from typing import Optional

from . import station_install, station_updates

FIRST_HELPING = "1.6.0"
ANSWER_SECONDS = 150          # a station checks in every 30 seconds
QUIET_SECONDS = 5 * 60        # no word during an install
KEEP_SECONDS = 6 * 3600
MAX_LOG = 20_000

_tasks: dict = {}
_lock = threading.Lock()


def can_help(device) -> bool:
    return (station_updates.is_station(device) and device.status == "online"
            and station_updates.key(device.device_version) >= station_updates.key(FIRST_HELPING))


def _add(device, kind: str, send: dict, **extra) -> dict:
    now = time.time()
    t = {"id": uuid.uuid4().hex, "device_id": device.id, "via": device.name, "kind": kind, "state": "waiting", "error": None,
         "send": send, "asked": now, "heard": None, **extra}
    with _lock:
        for k in [k for k, x in _tasks.items() if now - x["asked"] > KEEP_SECONDS
                  or (kind == "find" and x["device_id"] == device.id and x["kind"] == "find")]:
            del _tasks[k]
        _tasks[t["id"]] = t
    return t


def find(device) -> dict:
    return _add(device, "find", {}, found=[], public_key=None)


def install(device, ip: str, username: str, secret: str, script: str, entry: dict) -> dict:
    files = {"run.sh": script, "start.sh": station_install.WRAPPER}
    return _add(device, "install", {"ip": ip, "username": username, "secret": secret, "files": files},
                host=ip, name=entry["name"], key_id=entry["id"], step=0, steps=4, label="", lines=[], started=False, at=time.time())


def installing(device_id: str) -> Optional[dict]:
    return next((t for t in list(_tasks.values()) if t["device_id"] == device_id and t["kind"] == "install"
                 and current(t)["state"] in ("waiting", "running")), None)


def for_station(device_id: str) -> Optional[dict]:
    """What the check-in reply carries: the oldest task the station hasn't answered."""
    waiting = [t for t in list(_tasks.values()) if t["device_id"] == device_id and current(t)["state"] == "waiting"]
    if not waiting:
        return None
    t = min(waiting, key=lambda x: x["asked"])
    return {"id": t["id"], "kind": t["kind"], **t["send"]}


def get(task_id: str) -> Optional[dict]:
    t = _tasks.get(task_id)
    return current(t) if t else None


def current(t: dict) -> dict:
    """The task, with silence turned into an answer."""
    now = time.time()
    if t["state"] == "waiting" and now - t["asked"] > ANSWER_SECONDS:
        t.update(state="failed", error=f"{t['via']} didn't answer. Check that it's online, then try again.", send={})
    elif t["state"] == "running" and now - t["heard"] > QUIET_SECONDS:
        if t["kind"] == "install" and t["started"]:
            t.update(state="unknown", error=f"{t['via']} went quiet. The setup keeps going on the new Pi; it shows up here when it's done.")
        else:
            t.update(state="failed", error=f"{t['via']} went quiet. Try again.")
    return t


def answer(t: dict, body: dict) -> None:
    """From the station. Finished tasks don't change any more."""
    if t["state"] in ("done", "failed"):
        return
    t["heard"], t["send"] = time.time(), {}
    state = body.get("state")
    if state in ("running", "done", "failed", "unknown"):
        t["state"] = state
    if state in ("failed", "unknown"):
        t["error"] = str(body.get("error") or "The station couldn't do that.")[:300]
    if t["kind"] == "find" and state == "done":
        t["found"] = [{"ip": str(d.get("ip"))[:45], "hostname": (str(d["hostname"])[:80] if d.get("hostname") else None), "ssh": bool(d.get("ssh")),
                       "sure": d.get("sure") is not False}
                      for d in (body.get("found") or [])[:60] if isinstance(d, dict)]
        t["public_key"] = str(body.get("public_key") or "")[:2000]
    if t["kind"] == "install":
        t["started"] = t["started"] or bool(body.get("started"))
        if body.get("log") is not None and state == "running":
            station_install.read_log(t, str(body["log"])[-MAX_LOG:])


def public(t: dict) -> dict:
    out = {k: v for k, v in t.items() if k not in ("send", "asked", "heard", "at", "device_id")}
    if t["kind"] == "install":
        if not t["label"]:
            out["label"] = f"{t['via']} is signing in to it" if t["state"] == "running" else f"Asking {t['via']}"
        if t["state"] == "waiting":
            out["state"] = "running"
    return out
