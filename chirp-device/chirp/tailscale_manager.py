"""
Tailscale/Headscale integration for chirp-device.

Gives the device a second, stable IP reachable across networks — not
just on whichever local LAN it happens to share with the server —
without needing any change to how server_sync.py's own heartbeat or
the server's SSH terminal work otherwise; this module's only job is
producing that one extra IP string.

install.sh installs the tailscale CLIENT unconditionally (it's inert
until actually configured and connected), but never authenticates or
connects it — that only ever happens here, driven entirely by
config.yaml's own tailscale: section, since only the person running
this device actually has the auth key (and, for a self-hosted
Headscale instance instead of Tailscale's own cloud service, the
login_server URL) needed to do that safely.

Headscale itself is a SERVER — a self-hosted, open-source alternative
to Tailscale's own coordination service — and does NOT belong here.
It runs once, centrally, wherever it's deployed (e.g. alongside
chirp-server-instances on the same machine); this module is the
CLIENT side only, exactly like the plain `tailscale` CLI would be if
you configured it by hand yourself.
"""
import json
import logging
import os
import shutil
import subprocess
import threading
import time
from typing import Optional

logger = logging.getLogger("chirp.tailscale")
STATE_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "state", "tailnet.json")


class TailscaleManager:
    """
    Started once at daemon startup if tailscale.enabled is true.
    Brings the connection up in a background thread (tailscale up can
    block for several seconds on first auth), then periodically
    refreshes the cached IP so get_ip() is always a fast, non-blocking
    call for server_sync.py's own heartbeat loop to read.
    """

    REFRESH_INTERVAL_SECONDS = 120

    def __init__(self, config: dict):
        ts_cfg = (config or {}).get("tailscale", {}) or {}
        self.enabled: bool = ts_cfg.get("enabled", False)
        self.auth_key: str = ts_cfg.get("auth_key", "")
        self.login_server: str = ts_cfg.get("login_server", "")  # empty → Tailscale's own cloud
        self.hostname: str = ts_cfg.get("hostname", "")  # empty → let tailscale pick (usually the system hostname)
        self.server: str = (((config or {}).get("server_sync") or {}).get("server_url") or "").rstrip("/")
        self.error: Optional[str] = None      # shown on the Devices page
        self.by_server = False                # joined with a key from the Chirp server, not config.yaml
        self._cached_ip: Optional[str] = None
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._binary = shutil.which("tailscale")
        self._joining: Optional[threading.Thread] = None

    # ── Joined by the Chirp server ─────────────────────────────────────────────
    # The Devices page can connect a station to a tailnet: the check-in reply
    # carries a key that works once. tailscaled remembers the sign-in, so only
    # the address of the network and of the Chirp server are kept here.

    def _saved(self) -> dict:
        try:
            with open(STATE_PATH) as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def _resume(self) -> None:
        saved = self._saved()
        if not saved:
            return
        if saved.get("server") != self.server:
            # Set up again with another Chirp server: leave the old one's network.
            logger.info("Now connected to another Chirp server; leaving the previous Tailscale network")
            if self._binary:
                subprocess.run([self._binary, "logout"], capture_output=True, timeout=30)
            os.remove(STATE_PATH)
            return
        self.enabled = self.by_server = True
        self.login_server = saved.get("login_server", "")

    def join(self, offer: dict) -> None:
        """From the check-in reply: {"login_server", "auth_key"}. Runs in the
        background; the address or the error goes out with later check-ins."""
        if self.enabled or not isinstance(offer, dict) or (self._joining and self._joining.is_alive()):
            return
        self._joining = threading.Thread(target=self._join, args=(offer,), name="tailscale-join", daemon=True)
        self._joining.start()

    def _join(self, offer: dict) -> None:
        self.error = None
        if not self._binary:
            self._binary = shutil.which("tailscale")
        if not self._binary:
            self.error = "Tailscale isn't installed on this station. Run the setup command on it again."
            return
        have = subprocess.run([self._binary, "ip", "-4"], capture_output=True, text=True, timeout=10)
        if have.returncode == 0 and have.stdout.strip():
            self.error = "This station is already on a Tailscale network of its own, so Chirp left it alone."
            return
        self.login_server = str(offer.get("login_server") or "")
        self.auth_key = str(offer.get("auth_key") or "")
        self.by_server = True
        ok = self._ensure_up()
        self.auth_key = ""
        if not ok:
            self.by_server = False
            return
        os.makedirs(os.path.dirname(STATE_PATH), exist_ok=True)
        with open(STATE_PATH, "w") as f:
            json.dump({"login_server": self.login_server, "server": self.server}, f)
        self.enabled = True
        self.start()

    def start(self) -> None:
        if not self.enabled:
            try:
                self._resume()
            except Exception as e:
                logger.warning("Could not read the saved Tailscale state: %s", e)
        if not self.enabled:
            return
        if not self._binary:
            logger.warning(
                "tailscale.enabled is true but the tailscale binary isn't installed — "
                "re-run install.sh, or install manually: https://tailscale.com/download"
            )
            return
        if not self.by_server and (not self.auth_key or "PLACEHOLDER" in self.auth_key):
            logger.warning("tailscale.enabled is true but auth_key looks unset — skipping. Generate one from your Tailscale/Headscale admin console.")
            return
        self._thread = threading.Thread(target=self._run, name="TailscaleManager", daemon=True)
        self._thread.start()
        logger.info(
            "TailscaleManager started (login_server=%s)",
            self.login_server or "tailscale.com (default cloud service)",
        )

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=5)

    def get_ip(self) -> Optional[str]:
        """Non-blocking — returns whatever was cached by the last refresh, or None if not yet connected."""
        return self._cached_ip

    def _run(self) -> None:
        self._ensure_up()
        while not self._stop_event.is_set():
            self._refresh_ip()
            self._stop_event.wait(self.REFRESH_INTERVAL_SECONDS)

    def _ensure_up(self) -> bool:
        """
        Idempotent — safe to call on every startup even if already
        connected (tailscale up is itself idempotent: re-running it
        against an already-authenticated node is a fast no-op, not a
        re-auth). Runs synchronously in this manager's own background
        thread, never the main startup path, since first-time auth can
        take several seconds and nothing else needs to block on it.
        """
        cmd = [self._binary, "up"] + ([] if self.by_server else ["--accept-routes"])
        if self.login_server:
            cmd.append(f"--login-server={self.login_server}")
        if self.auth_key:
            cmd.append(f"--authkey={self.auth_key}")
        if self.hostname:
            cmd.append(f"--hostname={self.hostname}")
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            if result.returncode != 0:
                stderr = result.stderr.strip()[:500]
                self.error = ("Chirp isn't allowed to control Tailscale on this station. Run the setup command on it again."
                              if "Access denied" in stderr or "checkprefs" in stderr else
                              f"Tailscale didn't connect: {(stderr.splitlines() or ['no reason given'])[-1][:140]}")
                if "Access denied" in stderr or "checkprefs" in stderr:
                    # Found the hard way: tailscaled only lets root (or
                    # an explicitly granted "operator") control it, and
                    # this runs as whatever unprivileged user
                    # chirp-device's own service runs as. install.sh
                    # now grants operator permission automatically for
                    # a fresh Tailscale install — this is for anyone
                    # who installed the client before that existed, or
                    # installed it manually outside install.sh.
                    logger.warning(
                        "tailscale up failed: access denied — this user isn't a tailscale "
                        "operator yet. Fix with: sudo tailscale set --operator=%s (one-time, "
                        "then restart chirp-device)", os.environ.get("USER", "<this user>")
                    )
                else:
                    logger.warning("tailscale up failed (exit %d): %s", result.returncode, stderr)
            else:
                logger.info("tailscale up succeeded")
                self.error = None
                return True
        except subprocess.TimeoutExpired:
            logger.warning("tailscale up timed out after 60s — will retry on next refresh cycle")
            self.error = "Tailscale didn't connect within a minute."
        except Exception as e:
            logger.warning("tailscale up raised an exception: %s", e)
            self.error = "Tailscale didn't start on this station."
        return False

    def _refresh_ip(self) -> None:
        try:
            result = subprocess.run([self._binary, "ip", "-4"], capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                ip = result.stdout.strip().splitlines()[0].strip() if result.stdout.strip() else ""
                if ip and ip != self._cached_ip:
                    logger.info("Tailscale IP: %s", ip)
                self._cached_ip = ip or None
            else:
                # Not yet connected/authenticated (e.g. auth key expired,
                # awaiting manual approval on the admin console) — not
                # fatal, just means get_ip() keeps returning None until
                # it resolves. Re-attempt bringing the connection up,
                # in case this is a transient/recoverable failure.
                self._cached_ip = None
                self._ensure_up()
        except Exception as e:
            logger.debug("tailscale ip check failed: %s", e)
