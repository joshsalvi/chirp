"""
Setting up a Raspberry Pi that has no Chirp software yet, from the Devices
page, when the server and the Pi are on the same network.

The server signs in to the Pi over SSH with the username and password the
admin types, then runs the same script as the one-line command
(services/station_setup.py). The password is used for that sign-in and for
sudo on the Pi while the script runs; it isn't saved.
"""
import json
import logging
import os
import re
import shlex
import threading
import time
import uuid
from typing import Optional

logger = logging.getLogger("chirp.station_install")

MAX_SECONDS = 60 * 60
STEP = re.compile(r"== (\d)/(\d) (.+)")
_jobs: dict = {}
_lock = threading.Lock()

# sudo asks for a password on some Raspberry Pi OS versions. A small `sudo`
# ahead of the system's one answers from a file in memory (/dev/shm), which
# is removed when the script ends. Only fixed file names are ever removed.
WRAPPER = r"""#!/usr/bin/env bash
cd "$HOME/.chirp-setup" || exit 1
PW="/dev/shm/chirp-setup-$(id -u).pw"
trap 'rm -f "$PW" run.sh sudo' EXIT
if ! /usr/bin/sudo -n true 2>/dev/null; then
  printf '#!/bin/sh\ncat "%s"\n' "$PW" > ask
  printf '#!/bin/sh\nSUDO_ASKPASS="%s/ask" exec /usr/bin/sudo -A "$@"\n' "$PWD" > sudo
  chmod 700 ask sudo
  export PATH="$PWD:$PATH"
  sudo true || { echo "CHIRP-FAILED That user can't use sudo on this Pi."; exit 1; }
fi
if bash ./run.sh; then echo CHIRP-DONE; else echo CHIRP-FAILED; fi
"""


def connect(host: str, user: str, password: Optional[str], port: int = 22):
    import paramiko
    from . import device_net
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    keyfile = os.path.expanduser("~/.ssh/id_ed25519_chirp")
    c.connect(host, port=port, username=user, password=password or None, timeout=12, banner_timeout=15, auth_timeout=15,
              look_for_keys=False, allow_agent=False, key_filename=keyfile if os.path.exists(keyfile) else None,
              sock=device_net.paramiko_sock(host, port))
    return c


def run(c, command: str, stdin: str = "", timeout: int = 30) -> tuple:
    i, o, e = c.exec_command(command, timeout=timeout)
    if stdin:
        i.write(stdin)
    i.channel.shutdown_write()
    out = o.read().decode(errors="replace")
    return o.channel.recv_exit_status(), out, e.read().decode(errors="replace")


def why(e: Exception) -> str:
    n = type(e).__name__
    if n == "AuthenticationException":
        return "The Pi didn't accept that username and password."
    if isinstance(e, OSError) or n in ("NoValidConnectionsError", "SSHException"):
        return "Couldn't sign in to the Pi over SSH. Check that it's on, on this network, and that SSH is turned on."
    return str(e)[:200]


def start(host: str, user: str, password: str, script: str, port: int = 22) -> dict:
    """Signs in and starts the script. Raises when it can't; returns the job."""
    c = connect(host, user, password, port)
    try:
        _, out, _ = run(c, "uname -m")
        arch = out.strip()
        if arch and arch not in ("aarch64", "arm64", "x86_64"):
            raise ValueError(f"This Pi runs a 32-bit system ({arch}). Chirp needs Raspberry Pi OS (64-bit).")
        run(c, 'umask 077; mkdir -p "$HOME/.chirp-setup"; cat > "/dev/shm/chirp-setup-$(id -u).pw"', password + "\n")
        for name, text in (("run.sh", script), ("start.sh", WRAPPER)):
            run(c, f'umask 077; cat > "$HOME/.chirp-setup/{name}"', text)
        code, _, err = run(c, 'cd "$HOME/.chirp-setup" && (setsid nohup bash start.sh > log 2>&1 < /dev/null &) && echo started')
        if code:
            raise ValueError(err.strip()[:200] or "Couldn't start the setup on the Pi.")
    except Exception:
        c.close()
        raise
    job = {"id": uuid.uuid4().hex, "host": host, "state": "running", "step": 0, "steps": 4, "label": "Starting", "error": None,
           "lines": [], "at": time.time()}
    with _lock:
        for k in [k for k, j in _jobs.items() if time.time() - j["at"] > 6 * 3600]:
            del _jobs[k]
        _jobs[job["id"]] = job
    threading.Thread(target=_follow, args=(c, job), name="station-install", daemon=True).start()
    return public(job)


def read_log(job: dict, text: str) -> None:
    """Updates the job from the Pi's log."""
    plain = re.sub(r"\x1b\[[0-9;]*m", "", text)
    for m in STEP.finditer(plain):
        job.update(step=int(m.group(1)), steps=int(m.group(2)), label=m.group(3).strip())
    job["lines"] = [x[:200] for x in plain.splitlines() if x.strip() and not x.startswith("CHIRP-")][-12:]
    if "CHIRP-DONE" in plain:
        job.update(state="done", step=job["steps"], label="Installed")
    elif "CHIRP-FAILED" in plain:
        said = plain.split("CHIRP-FAILED", 1)[1].strip()
        job.update(state="failed", error=said or (job["lines"][-1] if job["lines"] else "The setup stopped."))


def _follow(c, job: dict) -> None:
    """The script keeps running on the Pi if this connection drops."""
    try:
        while job["state"] == "running" and time.time() - job["at"] < MAX_SECONDS:
            time.sleep(4)
            _, out, _ = run(c, 'tail -c 20000 "$HOME/.chirp-setup/log"')
            read_log(job, out)
        if job["state"] == "running":
            job.update(state="failed", error="It's still going after an hour. Look at ~/.chirp-setup/log on the Pi.")
    except Exception as e:  # noqa: BLE001
        logger.warning("Lost touch with %s: %s", job["host"], e)
        job.update(state="unknown", error="Lost touch with the Pi. The setup keeps going there; the station shows up here when it's done.")
    finally:
        c.close()


def get(job_id: str) -> Optional[dict]:
    j = _jobs.get(job_id)
    return public(j) if j else None


def public(j: dict) -> dict:
    return {k: v for k, v in j.items() if k != "at"}


# ── Stations too old to update themselves ────────────────────────────────────
# Python on the Pi, standard library only: fetch the package with the
# station's key, keep the version that's there, swap, restart. The new
# version's chirp_guard.py puts the old one back if it doesn't start.
UPDATER = r'''
import glob, hashlib, json, os, shutil, signal, subprocess, sys, tarfile, tempfile, time, urllib.request
A = json.loads(sys.stdin.readline())
def root():
    try:
        r = subprocess.run(["systemctl", "show", "chirp-device", "-p", "WorkingDirectory", "--value"], capture_output=True, text=True).stdout.strip()
    except OSError:
        r = ""
    for d in [r] + [os.path.expanduser(p) for p in ("~/chirp/chirp-device", "~/chirp-device", "~/chirp", "/opt/chirp-device")]:
        if d and os.path.exists(os.path.join(d, "main.py")) and os.path.exists(os.path.join(d, "chirp", "server_sync.py")):
            return d
    sys.exit("Couldn't find the station software on this Pi.")
R = root()
req = urllib.request.Request(A["url"], headers={"X-API-Key": A["key"], "User-Agent": "chirp-station"})
data = urllib.request.urlopen(req, timeout=120).read()
if hashlib.sha256(data).hexdigest() != A["sha256"]:
    sys.exit("The download didn't match its checksum.")
with tempfile.TemporaryDirectory() as tmp:
    pkg, new = os.path.join(tmp, "p.tar.gz"), os.path.join(tmp, "new")
    open(pkg, "wb").write(data)
    with tarfile.open(pkg) as t:
        top = os.path.realpath(new)
        for m in t.getmembers():
            if not (m.isfile() or m.isdir()) or not os.path.realpath(os.path.join(new, m.name)).startswith(top):
                sys.exit("Unexpected entry in the package.")
        t.extractall(new)
    sys.path.insert(0, new)
    import chirp_guard as g
    old = open(os.path.join(R, "VERSION")).read().strip()
    g.STATE = os.path.join(R, "state"); g.FILE = os.path.join(g.STATE, "update.json"); g.RELEASES = os.path.join(g.STATE, "releases")
    keep = os.path.join(g.RELEASES, old)
    os.makedirs(keep, exist_ok=True)
    for n in g.MANAGED:
        a, b = os.path.join(R, n), os.path.join(keep, n)
        if os.path.isdir(a):
            shutil.copytree(a, b, ignore=shutil.ignore_patterns("__pycache__"), dirs_exist_ok=True)
        elif os.path.exists(a):
            shutil.copy2(a, b)
    g.write({"state": "trying", "from": old, "to": A["version"], "starts": 0, "at": time.time()})
    g.put_in_place(new, R)
if subprocess.run(["sudo", "-n", "systemctl", "restart", "chirp-device"], capture_output=True).returncode:
    pid = subprocess.run(["systemctl", "show", "chirp-device", "-p", "MainPID", "--value"], capture_output=True, text=True).stdout.strip()
    if not pid.isdigit() or int(pid) < 2:
        sys.exit("Updated, but the station has to be restarted by hand: sudo systemctl restart chirp-device")
    os.kill(int(pid), signal.SIGKILL)   # systemd (Restart=on-failure) starts the new version
print("CHIRP-UPDATED", old, "to", A["version"])
'''


def update_args(server: str, key: str, device_id: str, entry: dict) -> str:
    return json.dumps({"url": f"{server}/api/v1/devices/{device_id}/package/{entry['version']}", "key": key,
                       "sha256": entry["sha256"], "version": entry["version"]})


def update_over_ssh(host: str, user: str, password: Optional[str], server: str, key: str, device_id: str, entry: dict) -> None:
    """Raises ValueError with a plain message when it doesn't work."""
    try:
        c = connect(host, user, password)
    except Exception as e:  # noqa: BLE001
        raise ValueError(why(e)) from None
    try:
        code, out, err = run(c, "python3 -c " + shlex.quote(UPDATER), update_args(server, key, device_id, entry) + "\n", timeout=240)
    except Exception as e:  # noqa: BLE001
        raise ValueError(why(e)) from None
    finally:
        c.close()
    if code or "CHIRP-UPDATED" not in out:
        raise ValueError((err.strip().splitlines() or ["The update didn't finish."])[-1][:300])
