"""
Station updates, pushed from the server.

The heartbeat reply can carry {"update": {"version", "sha256", "size"}}.
The station then downloads that package from its server with its device
key, checks it, keeps a copy of the version it's on, swaps the files in
and restarts. chirp_guard.py puts the old version back if the new one
can't start or can't reach the server.

config.yaml, recordings, models and the Python environment are never
replaced. The last three versions stay in state/releases for rolling back.
"""
import hashlib
import logging
import os
import re
import shutil
import subprocess
import sys
import tarfile
import threading
import time
from typing import Callable, Optional

import chirp_guard as guard

logger = logging.getLogger("chirp.updater")

KEEP = 3
MAX_BYTES = 40 * 1024 * 1024
REACH_SERVER_SECONDS = 15 * 60
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
RESTART_CODE = 75   # non-zero, so systemd's Restart=on-failure starts it again


def sha256_of(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def unpack(package: str, dest: str) -> None:
    """Regular files and folders only, all inside dest."""
    shutil.rmtree(dest, ignore_errors=True)
    os.makedirs(dest)
    root = os.path.realpath(dest)
    with tarfile.open(package, "r:gz") as t:
        total = 0
        for m in t.getmembers():
            target = os.path.realpath(os.path.join(root, m.name))
            if not (m.isfile() or m.isdir()) or not (target == root or target.startswith(root + os.sep)):
                raise ValueError(f"unexpected entry in the package: {m.name}")
            total += m.size
            if total > 4 * MAX_BYTES:
                raise ValueError("the package is too large")
            if m.isdir():
                os.makedirs(target, exist_ok=True)
                continue
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with t.extractfile(m) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out)
            os.chmod(target, 0o755 if m.mode & 0o100 else 0o644)


def check_code(folder: str, version: str) -> None:
    """The package says it's this version and every Python file compiles."""
    with open(os.path.join(folder, "VERSION")) as f:
        found = f.read().strip()
    if found != version:
        raise ValueError(f"the package is {found}, not {version}")
    for need in ("main.py", "chirp_guard.py", os.path.join("chirp", "updater.py")):
        if not os.path.exists(os.path.join(folder, need)):
            raise ValueError(f"{need} is missing from the package")
    for base, _, files in os.walk(folder):
        for n in files:
            if n.endswith(".py"):
                with open(os.path.join(base, n), "rb") as f:
                    compile(f.read(), n, "exec")


class Updater:
    def __init__(self, server_url: str, api_key: str, device_id: Callable[[], Optional[str]], version: str):
        self.server_url, self.api_key, self._device_id, self.version = server_url, api_key, device_id, version
        self.restart_requested = False
        self._busy = threading.Lock()
        self._started = time.monotonic()
        self._phase: Optional[dict] = None   # what's happening right now, for the server
        self._skip: Optional[str] = None     # a version that failed in this run

    # what the heartbeat reports
    def status(self) -> dict:
        d = guard.read()
        out = {k: d.get(k) for k in ("state", "from", "to", "error") if d.get(k)}
        if self._phase:
            out = dict(self._phase)
        out["kept"] = self.kept()
        return out

    def kept(self) -> list:
        try:
            return sorted((v for v in os.listdir(guard.RELEASES) if VERSION_RE.match(v) and v != self.version),
                          key=lambda v: [int(x) for x in v.split(".")], reverse=True)
        except OSError:
            return []

    def heartbeat_ok(self) -> None:
        """This version reached the server, so the update worked."""
        d = guard.read()
        if d.get("state") == "trying" and d.get("to") == self.version:
            guard.write({**d, "state": "ok", "at": time.time()})
            logger.info("Update to %s finished", self.version)
            self._prune()

    def check_reached(self) -> None:
        """After an update, no contact with the server for 15 minutes means going back."""
        if self.restart_requested or time.monotonic() - self._started < REACH_SERVER_SECONDS:
            return
        d = guard.read()
        if d.get("state") == "trying" and d.get("to") == self.version:
            if guard.go_back(d, f"{self.version} couldn't reach the server for 15 minutes."):
                logger.error("Update to %s couldn't reach the server; going back to %s", self.version, d.get("from"))
                self.restart_requested = True

    def offer(self, update: Optional[dict]) -> None:
        """From the heartbeat reply. Runs in the background; recording goes on meanwhile."""
        if not isinstance(update, dict) or self.restart_requested:
            return
        version = str(update.get("version") or "")
        if update.get("retry"):
            self._skip = None
        elif guard.read().get("state") in ("failed", "rolled_back") and guard.read().get("to") == version:
            return   # it already went wrong once; waits for someone to press Try again
        if not VERSION_RE.match(version) or version in (self.version, self._skip) or not self._busy.acquire(blocking=False):
            return
        threading.Thread(target=self._run, args=(version, str(update.get("sha256") or "")), name="Updater", daemon=True).start()

    def _run(self, version: str, sha: str) -> None:
        work = os.path.join(guard.STATE, "updates")
        try:
            self._phase = {"state": "downloading", "from": self.version, "to": version}
            os.makedirs(work, exist_ok=True)
            package, folder = os.path.join(work, "package.tar.gz"), os.path.join(work, "unpacked")
            self._download(version, package)
            if not sha or sha256_of(package) != sha:
                raise ValueError("the download didn't match its checksum")
            unpack(package, folder)
            check_code(folder, version)
            self._phase = {"state": "installing", "from": self.version, "to": version}
            self._requirements(folder)
            self._keep_current()
            guard.write({"state": "trying", "from": self.version, "to": version, "starts": 0, "at": time.time()})
            guard.put_in_place(folder)
            self._phase = {"state": "restarting", "from": self.version, "to": version}
            logger.info("Updated files from %s to %s; restarting", self.version, version)
            self.restart_requested = True
        except Exception as e:  # noqa: BLE001
            logger.error("Update to %s failed: %s", version, e)
            self._skip = version
            self._phase = {"state": "failed", "from": self.version, "to": version, "error": str(e)[:300]}
            guard.write({**self._phase, "at": time.time()})
            # Files are only swapped in the last step; if that's where it broke, put them back.
            kept = os.path.join(guard.RELEASES, self.version)
            if os.path.exists(os.path.join(kept, "main.py")):
                try:
                    guard.put_in_place(kept)
                except Exception as e2:  # noqa: BLE001
                    logger.error("Couldn't restore %s: %s", self.version, e2)
        finally:
            shutil.rmtree(work, ignore_errors=True)
            self._busy.release()

    def _download(self, version: str, path: str) -> None:
        import requests
        from .server_sync import _ca_bundle
        url = f"{self.server_url}/api/v1/devices/{self._device_id()}/package/{version}"
        with requests.get(url, headers={"X-API-Key": self.api_key}, stream=True, timeout=(15, 120), verify=_ca_bundle()) as r:
            if r.status_code != 200:
                raise ValueError(f"the server answered {r.status_code}")
            n = 0
            with open(path, "wb") as f:
                for block in r.iter_content(1 << 16):
                    n += len(block)
                    if n > MAX_BYTES:
                        raise ValueError("the package is too large")
                    f.write(block)

    def _requirements(self, folder: str) -> None:
        """Installs Python packages only when the list changed."""
        def lines(p):
            try:
                with open(p) as f:
                    return sorted(x.split("#")[0].strip() for x in f if x.split("#")[0].strip())
            except OSError:
                return []
        new = os.path.join(folder, "requirements.txt")
        if lines(new) == lines(os.path.join(guard.HERE, "requirements.txt")):
            return
        logger.info("Installing changed Python packages")
        r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r", new], capture_output=True, text=True, timeout=1800)
        if r.returncode:
            raise ValueError("couldn't install its Python packages: " + (r.stderr or r.stdout).strip()[-200:])

    def _keep_current(self) -> None:
        dest = os.path.join(guard.RELEASES, self.version)
        shutil.rmtree(dest, ignore_errors=True)
        os.makedirs(dest)
        for name in guard.MANAGED:
            a = os.path.join(guard.HERE, name)
            if os.path.isdir(a):
                shutil.copytree(a, os.path.join(dest, name), ignore=shutil.ignore_patterns("__pycache__"))
            elif os.path.exists(a):
                shutil.copy2(a, os.path.join(dest, name))

    def _prune(self) -> None:
        for v in self.kept()[KEEP:]:
            shutil.rmtree(os.path.join(guard.RELEASES, v), ignore_errors=True)
