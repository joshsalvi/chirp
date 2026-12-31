"""
One-line station setup.

An admin taps Add a station; the server makes a device key and a setup
code that lasts 24 hours. On the Pi, one command does the rest:

    curl -fsSL https://SERVER/install/CODE | bash

/install/CODE (api/station_setup.py) returns a script that downloads the
station software, runs install.sh, writes the server address and key into
config.yaml and starts the service. The code is stored on the key's entry
in AppSettings.device_api_keys; on a multi-site server it starts with the
site's prefix (services/site_links.py) so the Pi's request finds the site.
"""
import contextlib
import uuid
from datetime import timedelta
from typing import Iterator, Optional, Tuple

from .site_links import new_token, open_site_db, utcnow

CODE_HOURS = 24


def clean_name(name: Optional[str]) -> str:
    """Letters, digits, spaces and a little punctuation: it goes into a
    shell script and config.yaml."""
    import re
    return re.sub(r"[^\w .,()#&+-]", "", name or "").strip()[:60] or "Station"


def create(db, name: str, kind: str = "pi") -> dict:
    """A new device key with a setup code (kind "camera": no setup code; the
    key goes into the Chirp Network Bridge). Returns the key's entry."""
    import secrets
    from ..models import AppSettings
    s = db.query(AppSettings).first()
    if s is None:
        s = AppSettings(id=1)
        db.add(s)
    now = utcnow()
    entry = {
        "id": str(uuid.uuid4()),
        "name": clean_name(name),
        "key": "chirp-" + secrets.token_urlsafe(32),
        "created_at": now.isoformat(),
        "setup_code": new_token(9),
        "setup_expires": (now + timedelta(hours=CODE_HOURS)).isoformat(),
    }
    if kind == "camera":
        entry.update(kind="camera", setup_code=None, setup_expires=now.isoformat())
    s.device_api_keys = list(s.device_api_keys or []) + [entry]
    db.commit()
    return entry


def renew(db, key_id: Optional[str]) -> Optional[dict]:
    """A fresh setup code on a key a station already has, so the same command
    updates that station in place."""
    from ..models import AppSettings
    s = db.query(AppSettings).first()
    out, keys = None, []
    for k in (s.device_api_keys or []) if s else []:
        if k.get("id") == key_id and k.get("kind") in (None, "pi"):
            k = out = {**k, "setup_code": new_token(9), "setup_expires": (utcnow() + timedelta(hours=CODE_HOURS)).isoformat()}
        keys.append(k)
    if out:
        s.device_api_keys = keys
        db.commit()
    return out


def forget(db, key_id: str) -> None:
    """Removes a new key that no station ever used."""
    from ..models import AppSettings
    s = db.query(AppSettings).first()
    if s:
        s.device_api_keys = [k for k in s.device_api_keys or [] if k.get("id") != key_id]
        db.commit()


def _live(entry: dict) -> bool:
    try:
        from datetime import datetime
        return datetime.fromisoformat(entry["setup_expires"]) > utcnow()
    except Exception:
        return False


@contextlib.contextmanager
def open_code(code: str, kinds: Tuple[Optional[str], ...] = (None, "pi")) -> Iterator[Tuple[Optional[object], Optional[dict]]]:
    """(db, key entry) for a live setup code of one of these kinds, else
    (None, None). Pi codes by default: a bridge's code never yields an
    install script with the bridge key in it."""
    from ..models import AppSettings
    with open_site_db(code) as db:
        s = db.query(AppSettings).first() if db is not None else None
        for k in (s.device_api_keys or []) if s else []:
            if k.get("setup_code") == code and k.get("kind") in kinds and _live(k):
                yield db, k
                return
        yield None, None


def mark_fetched(db, key_id: str) -> None:
    """Counts script downloads on the key, so Devices can show the station
    is on its way before it first checks in."""
    from ..models import AppSettings
    s = db.query(AppSettings).first()
    keys = []
    for k in s.device_api_keys or []:
        if k.get("id") == key_id:
            k = {**k, "setup_fetched_at": utcnow().isoformat(), "setup_fetches": int(k.get("setup_fetches") or 0) + 1}
        keys.append(k)
    s.device_api_keys = keys
    db.commit()


def script(server: str, entry: dict) -> str:
    """The bash script the Pi runs. Values are single-quoted for bash after
    refusing anything that could break out of the quotes."""
    def q(v: str) -> str:
        v = str(v)
        if any(c in v for c in "'\n\r\\"):
            raise ValueError("unsafe value")
        return f"'{v}'"
    expires = entry.get("setup_expires", "")[:16].replace("T", " ")
    return f"""#!/usr/bin/env bash
# Chirp station setup for {entry['name']!s}. This code works until {expires} UTC.
# It downloads the station software, installs it (10-20 minutes on a Pi 5),
# connects it to {server} and starts it.
set -euo pipefail
SERVER={q(server)}
KEY={q(entry['key'])}
NAME={q(entry['name'])}
CODE={q(entry['setup_code'])}
DIR="${{CHIRP_DIR:-$HOME/chirp}}"

# Everything runs inside main(), so bash has read the whole script before
# any step starts (curl | bash would otherwise let a step read the rest).
main() {{
say()  {{ printf '\\n\\033[1;32m== %s\\033[0m\\n' "$*"; }}
fail() {{ printf '\\n\\033[1;31m%s\\033[0m\\n' "$*" >&2; exit 1; }}

[ "$(id -u)" -ne 0 ] || fail "Run this as your normal user, not with sudo. It asks for sudo when it needs it."
[ "$(uname -m)" = "aarch64" ] || printf 'Note: this is built for a 64-bit Raspberry Pi; found %s.\\n' "$(uname -m)"
curl -fsS -o /dev/null --max-time 15 "$SERVER/api/v1/health" || fail "Can't reach $SERVER from this Pi. Check its network, then run the command again."

say "1/4 Downloading Chirp"
# An installed station is updated where it is; its config.yaml stays.
HAVE="$(systemctl show chirp-device -p WorkingDirectory --value 2>/dev/null || true)"
if [ -n "$HAVE" ] && [ -f "$HAVE/main.py" ]; then HERE="$HAVE"; else HERE="$DIR/chirp-device"; fi
mkdir -p "$HERE"
curl -fsSL --max-time 300 "$SERVER/install/$CODE/package" | tar -xz -C "$HERE"
cd "$HERE"
[ -f config.yaml ] || cp config.yaml.public config.yaml

say "2/4 Installing (10-20 minutes)"
./install.sh < /dev/null

say "3/4 Connecting to $SERVER as $NAME"
if grep -qF "$KEY" config.yaml; then echo "Already connected."
else ./venv/bin/python tools/set_server.py config.yaml --server "$SERVER" --key "$KEY" --name "$NAME"; fi

say "4/4 Starting the station"
sudo systemctl restart chirp-device
sleep 5
if systemctl is-active --quiet chirp-device; then
  say "Done. $NAME shows up in Devices within a minute."
  echo "Logs: journalctl -u chirp-device -f"
else
  fail "The service didn't start. See: journalctl -u chirp-device -n 50"
fi
}}
main "$@"
"""
