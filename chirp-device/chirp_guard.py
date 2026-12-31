"""
Runs first in main.py, before anything that an update could have broken.

After an update, state/update.json says "trying". The station has three
starts and 15 minutes to get a heartbeat through to its server (updater.py
marks it "ok"). If it can't, the version it had before goes back in place.
Standard library only, and never raises.
"""
import json
import os
import shutil
import time

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "state")
FILE = os.path.join(STATE, "update.json")
RELEASES = os.path.join(STATE, "releases")
MAX_STARTS = 3

# What an update replaces. Everything else on the Pi stays: config.yaml,
# the venv, recordings, logs, downloaded models and state.
MANAGED = ("chirp", "tools", "fonts", "tests", "main.py", "chirp_guard.py", "VERSION", "README.md", "SETUP.md", "RESPEAKER.md",
           "requirements.txt", "requirements-coral.txt", "config.yaml.public", "chirp-device.service", "install.sh",
           "install-coral.sh", "install-respeaker-hat.sh", "fix-argon-oled.sh", "fix-gasket.sh", "test_mic_noise.py")


def read() -> dict:
    try:
        with open(FILE) as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def write(d: dict) -> None:
    os.makedirs(STATE, exist_ok=True)
    tmp = FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(d, f, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, FILE)


def put_in_place(src: str, root: str = HERE) -> None:
    """Swaps in the managed files from src. Each one is copied next to the
    old one first, then renamed, so a power cut leaves whole files."""
    for name in MANAGED:
        a, b = os.path.join(src, name), os.path.join(root, name)
        new, old = b + ".new", b + ".old"
        for p in (new, old):
            shutil.rmtree(p, ignore_errors=True) if os.path.isdir(p) else (os.path.exists(p) and os.remove(p))
        if not os.path.exists(a):
            continue
        shutil.copytree(a, new) if os.path.isdir(a) else shutil.copy2(a, new)
        if os.path.exists(b):
            os.replace(b, old)
        os.replace(new, b)
        shutil.rmtree(old, ignore_errors=True) if os.path.isdir(old) else (os.path.exists(old) and os.remove(old))


def go_back(d: dict, why: str) -> bool:
    src = os.path.join(RELEASES, str(d.get("from")))
    if not os.path.exists(os.path.join(src, "main.py")):
        write({**d, "state": "failed", "error": why + " The earlier version isn't on the Pi, so it stayed on this one."})
        return False
    put_in_place(src)
    write({**d, "state": "rolled_back", "error": why, "at": time.time()})
    return True


def check() -> None:
    """Called at the top of main.py."""
    try:
        d = read()
        if d.get("state") != "trying":
            return
        d["starts"] = int(d.get("starts") or 0) + 1
        write(d)
        if d["starts"] > MAX_STARTS and go_back(d, f"{d.get('to')} didn't start."):
            print(f"chirp: version {d.get('to')} didn't start; back on {d.get('from')}", flush=True)
            os._exit(75)   # systemd starts the restored version
    except Exception as e:  # noqa: BLE001  a broken guard must not stop the station
        print(f"chirp: update check skipped: {e}", flush=True)
