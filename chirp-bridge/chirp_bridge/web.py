"""The bridge's web page (port 8095): pair with Chirp once, then add, test,
pause and remove cameras. Camera addresses and passwords stay in
DATA_DIR/bridge.json on this machine; Chirp gets names and status only."""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Optional
from urllib.parse import urlparse

import requests

from .network_source import check_url, redact

logger = logging.getLogger("chirp_bridge.web")
HERE = os.path.dirname(os.path.abspath(__file__))
SESSION_TTL = 7 * 24 * 3600
EXAMPLE = re.compile(r"CAMERA-IP|USER:PASSWORD", re.I)


def hash_pw(pw: str, salt: Optional[str] = None) -> str:
    salt = salt or secrets.token_hex(16)
    return f"{salt}${hashlib.pbkdf2_hmac('sha256', pw.encode(), bytes.fromhex(salt), 200_000).hex()}"


def check_pw(pw: str, stored) -> bool:
    try:
        salt = stored.split("$", 1)[0]
    except AttributeError:
        return False
    return hmac.compare_digest(hash_pw(pw, salt), stored)


def looks_like_address(name: str) -> bool:
    return bool(re.search(r"://|^\s*rtsps?:|^\s*\S+:\S+@", name or "", re.I))


class Page:
    def __init__(self, store, fleet, port: int, verify_tls: bool = True):
        self.store, self.fleet, self.port, self.verify_tls = store, fleet, port, verify_tls
        self.sessions: dict = {}
        self.page_url: Optional[str] = store.data.get("page_url")

    # ── Chirp calls (bridge key) ─────────────────────────────────────────
    @property
    def server(self) -> Optional[str]:
        return self.store.data.get("server_url")

    def chirp(self, method: str, path: str, **kw) -> requests.Response:
        key = self.store.data.get("bridge_key")
        if not (self.server and key):
            raise RuntimeError("Pair this bridge with Chirp first.")
        return requests.request(method, f"{self.server}{path}", headers={"X-API-Key": key},
                                timeout=20, verify=self.verify_tls, **kw)

    def bridge_heartbeat(self) -> None:
        if not self.store.data.get("bridge_key"):
            return
        from .bridge import __version__
        try:
            r = self.chirp("POST", "/api/v1/bridge/heartbeat", json={"url": self.page_url, "version": __version__})
            self.store.data["chirp_ok"] = r.status_code < 300
            if r.status_code == 401:
                self.store.data["chirp_error"] = "Chirp no longer knows this bridge (removed in Devices?). Pair it again."
            else:
                self.store.data.pop("chirp_error", None)
        except Exception as e:  # noqa: BLE001
            self.store.data["chirp_ok"] = False
            self.store.data["chirp_error"] = f"Can't reach Chirp: {str(e)[:120]}"

    # ── camera operations ────────────────────────────────────────────────
    def _cfg(self, c: dict) -> dict:
        return {**c, "server_url": self.server}

    def add_camera(self, body: dict) -> dict:
        name = (body.get("name") or "").strip()[:60]
        url = (body.get("url") or "").strip()
        if not name or looks_like_address(name):
            raise ValueError("Give the camera a plain name (the stream address goes in the address box).")
        if not url:
            raise ValueError("Paste the camera's stream address.")
        if EXAMPLE.search(url):
            raise ValueError("That's the example address. Use your camera's.")
        check_url(url)
        hours, duty = self._schedule(body)
        r = self.chirp("POST", "/api/v1/bridge/cameras", json={"name": name})
        if r.status_code >= 300:
            raise ValueError(_detail(r))
        k = r.json()
        cam = {"id": str(uuid.uuid4()), "key_id": k["key_id"], "name": k["name"], "url": url,
               "api_key": k["key"], "hours": hours, "duty": duty, "paused": False}
        with self.store.lock:
            self.store.data["cameras"].append(cam)
            self.store.save()
        self.fleet.add(self._cfg(cam))
        return {"id": cam["id"], "name": cam["name"]}

    @staticmethod
    def _schedule(body: dict):
        from .bridge import parse_duty, parse_hours
        hours = (body.get("hours") or "").strip() or None
        duty = (body.get("duty") or "").strip() or None
        try:                      # the parsers exit with a message on the command line
            parse_hours(hours)
        except SystemExit:
            raise ValueError("Listening hours look like 05:00-21:00.")
        try:
            parse_duty(duty)
        except SystemExit:
            raise ValueError("Listen looks like 30/300: 30 s on out of every 300 s, at least 10 s on.")
        return hours, duty

    def edit_camera(self, cam_id: str, body: dict) -> None:
        cam = self.store.camera(cam_id)
        if not cam:
            raise KeyError(cam_id)
        restart = False
        if "hours" in body or "duty" in body:          # check before changing anything
            sched = self._schedule({"hours": body.get("hours", cam.get("hours")),
                                    "duty": body.get("duty", cam.get("duty"))})
        if "name" in body and (body["name"] or "").strip() != cam["name"]:
            name = (body["name"] or "").strip()[:60]
            if not name or looks_like_address(name):
                raise ValueError("Give the camera a plain name.")
            r = self.chirp("PATCH", f"/api/v1/bridge/cameras/{cam['key_id']}", json={"name": name})
            if r.status_code >= 300:
                raise ValueError(_detail(r))
            cam["name"] = r.json()["name"]
            restart = True
        if "url" in body and (body["url"] or "").strip() and body["url"].strip() != cam["url"]:
            url = body["url"].strip()
            if EXAMPLE.search(url):
                raise ValueError("That's the example address. Use your camera's.")
            check_url(url)
            cam["url"] = url
            restart = True
        if "hours" in body or "duty" in body:
            cam["hours"], cam["duty"] = sched
            restart = True
        if "paused" in body:
            cam["paused"] = bool(body["paused"])
            st = self.fleet.get(cam_id)
            if st and not restart:
                st.paused = cam["paused"]
                st.apply_schedule()
        with self.store.lock:
            self.store.save()
        if restart:
            self.fleet.add(self._cfg(cam))

    def remove_camera(self, cam_id: str) -> None:
        cam = self.store.camera(cam_id)
        if not cam:
            raise KeyError(cam_id)
        try:
            r = self.chirp("DELETE", f"/api/v1/bridge/cameras/{cam['key_id']}")
            if r.status_code not in (204, 404, 401):
                raise ValueError(_detail(r))
        except requests.RequestException as e:
            raise ValueError(f"Can't reach Chirp to remove it there: {e}")
        self.fleet.remove(cam_id)
        with self.store.lock:
            self.store.data["cameras"] = [c for c in self.store.data["cameras"] if c["id"] != cam_id]
            self.store.save()

    def pair(self, server: str, code: str, page_url: Optional[str]) -> dict:
        from .bridge import __version__
        server = (server or "").strip().rstrip("/")
        if not re.match(r"^https?://[^\s/]+(:\d+)?$", server):
            raise ValueError("Chirp address looks like https://ourchirp.com")
        r = requests.post(f"{server}/api/v1/bridge/claim", timeout=20, verify=self.verify_tls,
                          json={"code": (code or "").strip(), "url": page_url, "version": __version__})
        if r.status_code >= 300:
            raise ValueError(_detail(r))
        d = r.json()
        with self.store.lock:
            if self.store.data.get("server_url") and self.store.data["server_url"] != server and self.store.data["cameras"]:
                raise ValueError("This bridge has cameras on another Chirp. Remove them first.")
            self.store.data.update(server_url=server, bridge_key=d["key"], bridge_id=d["bridge_id"],
                                   bridge_name=d["name"], page_url=page_url, chirp_ok=True)
            self.store.data.pop("chirp_error", None)
            self.store.save()
        self.page_url = page_url
        # Cameras kept from an earlier pairing start again with the new key.
        for c in self.store.data["cameras"]:
            self.fleet.add(self._cfg(c))
        return {"name": d["name"]}

    def state(self) -> dict:
        d = self.store.data
        cams = []
        for cam_id, st in self.fleet.snapshot():
            src = self.fleet.sources.get(cam_id, "page")
            c = self.store.camera(cam_id) or {}
            s = st.status()
            cams.append({"id": cam_id, "source": src, "name": st.name, "address": redact(st.url),
                         "hours": c.get("hours"), "duty": c.get("duty"), "paused": bool(getattr(st, "paused", False)),
                         "paired": bool(getattr(st, "device_id", None)), **{k: s.get(k) for k in (
                             "state", "level_dbfs", "codec", "source_rate", "advice", "error", "events", "uploaded",
                             "failed", "with_speech", "noise_floor_db")}})
        from .bridge import __version__
        return {"authed": True, "version": __version__, "server_url": d.get("server_url"),
                "default_server": os.environ.get("BRIDGE_DEFAULT_SERVER") or "https://ourchirp.com",
                "paired": bool(d.get("bridge_key")), "bridge_name": d.get("bridge_name"),
                "chirp_error": d.get("chirp_error"), "speech_filter": d.get("speech_filter", True), "cameras": cams}


def _detail(r: requests.Response) -> str:
    try:
        return str(r.json().get("detail") or r.text)[:300]
    except ValueError:
        return f"Chirp answered HTTP {r.status_code}"


def make_handler(page: Page):
    store = page.store

    class Handler(BaseHTTPRequestHandler):
        server_version = "chirp-bridge"

        def log_message(self, *a):
            pass

        def _json(self, code: int, obj) -> None:
            b = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def _sid(self):
            for part in (self.headers.get("Cookie") or "").split(";"):
                k, _, v = part.strip().partition("=")
                if k == "cb_session":
                    return v
            return None

        def _authed(self) -> bool:
            sid = self._sid()
            return bool(sid and page.sessions.get(sid, 0) > time.time())

        def _ok_session(self) -> None:
            sid = secrets.token_urlsafe(32)
            page.sessions[sid] = time.time() + SESSION_TTL
            b = b"{}"
            self.send_response(200)
            self.send_header("Set-Cookie", f"cb_session={sid}; HttpOnly; SameSite=Strict; Path=/; Max-Age={SESSION_TTL}")
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def _page_url(self) -> Optional[str]:
            host = self.headers.get("Host") or ""
            if os.environ.get("BRIDGE_PUBLIC_URL"):
                return os.environ["BRIDGE_PUBLIC_URL"].rstrip("/")
            return f"http://{host}" if re.match(r"^[A-Za-z0-9.\-\[\]:]+$", host) else None

        def do_GET(self):
            path = urlparse(self.path).path
            if path in ("/", "/index.html"):
                with open(os.path.join(HERE, "ui.html"), "rb") as f:
                    b = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'")
                self.send_header("X-Frame-Options", "DENY")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)
                return
            if path == "/healthz":
                return self._json(200, {"ok": True})
            if path == "/api/state":
                if not store.data.get("ui_hash"):
                    return self._json(200, {"setup_needed": True, "authed": False})
                if not self._authed():
                    return self._json(200, {"setup_needed": False, "authed": False})
                return self._json(200, page.state())
            self._json(404, {"error": "not found"})

        def do_POST(self):
            self._write("POST")

        def do_PATCH(self):
            self._write("PATCH")

        def do_DELETE(self):
            self._write("DELETE")

        def _write(self, method: str):
            path = urlparse(self.path).path
            if self.headers.get("X-Requested-With") != "chirp-bridge":
                return self._json(403, {"error": "bad request"})
            n = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(n) or b"{}") if 0 < n < 65536 else {}
            except ValueError:
                body = {}
            if method == "POST" and path == "/api/ui/setup":
                if store.data.get("ui_hash"):
                    return self._json(409, {"error": "already set"})
                if len(body.get("password") or "") < 8:
                    return self._json(400, {"error": "Use at least 8 characters."})
                store.data["ui_hash"] = hash_pw(body["password"])
                store.save()
                return self._ok_session()
            if method == "POST" and path == "/api/ui/login":
                if not check_pw(body.get("password") or "", store.data.get("ui_hash")):
                    time.sleep(1.5)
                    return self._json(401, {"error": "Wrong password."})
                return self._ok_session()
            if not self._authed():
                return self._json(401, {"error": "Unlock the page first."})
            try:
                return self._json(*self._route(method, path, body))
            except KeyError:
                return self._json(404, {"error": "No such camera."})
            except (ValueError, RuntimeError) as e:
                return self._json(400, {"error": str(e)})
            except requests.RequestException as e:
                return self._json(502, {"error": f"Can't reach Chirp: {str(e)[:160]}"})
            except Exception as e:  # noqa: BLE001  never drop the connection without an answer
                logger.exception("page %s %s", method, path)
                return self._json(500, {"error": f"Something went wrong: {str(e)[:160]}"})

        def _route(self, method: str, path: str, body: dict):
            if method == "POST" and path == "/api/ui/logout":
                page.sessions.pop(self._sid() or "", None)
                return 200, {}
            if method == "POST" and path == "/api/ui/password":
                if not check_pw(body.get("old") or "", store.data.get("ui_hash")):
                    return 401, {"error": "Current password is wrong."}
                if len(body.get("new") or "") < 8:
                    return 400, {"error": "Use at least 8 characters."}
                store.data["ui_hash"] = hash_pw(body["new"]); store.save(); page.sessions.clear()
                return 200, {}
            if method == "POST" and path == "/api/pair":
                return 200, page.pair(body.get("server_url"), body.get("code"), self._page_url())
            if method == "POST" and path == "/api/probe":
                from .network_source import probe
                url = (body.get("url") or "").strip()
                if EXAMPLE.search(url):
                    raise ValueError("That's the example address. Use your camera's.")
                return 200, probe(url, listen_seconds=3.0).to_dict()
            if method == "POST" and path == "/api/discover":
                from .discover import discover
                return 200, {"found": discover()}
            if method == "POST" and path == "/api/find":
                from .discover import try_brands
                ip = (body.get("ip") or "").strip()
                if not re.match(r"^[A-Za-z0-9.\-]+$", ip):
                    raise ValueError("Camera IP looks like 192.168.1.50")
                r = try_brands(ip, body.get("user") or "", body.get("password") or "")
                return 200, {"ok": r["ok"], "url": r.get("url"), "codec": (r.get("result") or {}).get("codec"),
                             "tried": len(r.get("tried") or []), "error": (r.get("result") or {}).get("error")}
            if method == "POST" and path == "/api/cameras":
                return 201, page.add_camera(body)
            m = re.match(r"^/api/cameras/([\w-]+)$", path)
            if m and method == "PATCH":
                page.edit_camera(m.group(1), body)
                return 200, {}
            if m and method == "DELETE":
                page.remove_camera(m.group(1))
                return 200, {}
            if method == "POST" and path == "/api/settings":
                if "speech_filter" in body:
                    store.data["speech_filter"] = bool(body["speech_filter"]); store.save()
                return 200, {"note": "Speech filter applies after the bridge restarts."}
            return 404, {"error": "not found"}

    return Handler


def start_page(store, fleet, port: int) -> Page:
    page = Page(store, fleet, port)
    srv = ThreadingHTTPServer(("0.0.0.0", port), make_handler(page))
    threading.Thread(target=srv.serve_forever, daemon=True, name="page").start()
    logger.info("Bridge page on port %d", port)
    return page
