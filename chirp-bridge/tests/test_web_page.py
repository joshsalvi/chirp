"""The bridge's web page end to end: real bridge process, real audio stream,
a fake Chirp that records what the bridge asks of it."""
import json
import os
import socket
import stat
import subprocess
import sys
import threading
import time
from functools import partial
from http.server import BaseHTTPRequestHandler, SimpleHTTPRequestHandler, ThreadingHTTPServer

import pytest
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHIRP = {"claims": [], "cameras": {}, "pairs": [], "renames": [], "deletes": [], "beats": 0, "bridge_beats": []}
KEY = "chirpb-test"


class FakeChirp(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _j(self, code, obj=None):
        b = json.dumps(obj or {}).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}") if n else {}

    def _bridge_ok(self):
        return self.headers.get("X-API-Key") == KEY

    def do_GET(self):
        if self.path == "/api/v1/health":
            return self._j(200, {"version": "0.6.6.b"})
        self._j(404)

    def do_POST(self):
        b = self._body()
        if self.path == "/api/v1/bridge/claim":
            CHIRP["claims"].append(b)
            if b.get("code") != "SITE-good":
                return self._j(404, {"detail": "That code isn't valid or has expired."})
            return self._j(200, {"bridge_id": "b1", "name": "Test bridge", "key": KEY})
        if self.path == "/api/v1/bridge/cameras":
            if not self._bridge_ok():
                return self._j(401, {"detail": "no"})
            kid = f"k{len(CHIRP['cameras']) + 1}"
            CHIRP["cameras"][kid] = b["name"]
            return self._j(201, {"key_id": kid, "name": b["name"], "key": f"chirp-cam-{kid}"})
        if self.path == "/api/v1/bridge/heartbeat":
            CHIRP["bridge_beats"].append(b); return self._j(200, {"ok": True})
        if self.path == "/api/v1/devices/pair":
            CHIRP["pairs"].append(b); return self._j(200, {"device_id": "dev-" + b["api_key"][-2:]})
        if self.path.endswith("/heartbeat"):
            CHIRP["beats"] += 1; return self._j(200, {})
        if self.path == "/api/v1/recordings/upload":
            return self._j(201, {"id": "r1"})
        self._j(404)

    def do_PATCH(self):
        b = self._body()
        if self.path.startswith("/api/v1/bridge/cameras/") and self._bridge_ok():
            CHIRP["renames"].append((self.path.rsplit("/", 1)[1], b["name"]))
            return self._j(200, {"key_id": self.path.rsplit("/", 1)[1], "name": b["name"]})
        self._j(404)

    def do_DELETE(self):
        if self.path.startswith("/api/v1/bridge/cameras/") and self._bridge_ok():
            CHIRP["deletes"].append(self.path.rsplit("/", 1)[1])
            self.send_response(204); self.end_headers(); return
        self._j(404)


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


@pytest.fixture(scope="module")
def env(tmp_path_factory):
    media = tmp_path_factory.mktemp("media")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=3000:duration=600",
                    "-ar", "44100", "-c:a", "aac", "-f", "adts", str(media / "tone.aac")], check=True)
    files = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(media)))
    chirp = ThreadingHTTPServer(("127.0.0.1", 0), FakeChirp)
    for srv in (files, chirp):
        threading.Thread(target=srv.serve_forever, daemon=True).start()
    data = str(tmp_path_factory.mktemp("data"))
    port = free_port()
    e = dict(os.environ, BRIDGE_DATA=data, BRIDGE_UI_PORT=str(port), CHIRP_BRIDGE_CONFIG="/nonexistent.yaml",
             BRIDGE_RUN_AS_ROOT="1", PYTHONPATH=ROOT)
    for k in ("CAMERA_URL", "STATION_KEY"):
        e.pop(k, None)

    def start():
        p = subprocess.Popen([sys.executable, "-m", "chirp_bridge"], env=e, cwd=ROOT,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        for _ in range(100):
            try:
                requests.get(f"http://127.0.0.1:{port}/healthz", timeout=1); return p
            except requests.RequestException:
                time.sleep(0.2)
        raise RuntimeError(p.stdout.read().decode()[-2000:] if p.poll() is not None else "page did not start")

    p = start()
    ctx = {"base": f"http://127.0.0.1:{port}", "data": data, "start": start,
           "chirp": f"http://127.0.0.1:{chirp.server_address[1]}",
           "stream": f"http://127.0.0.1:{files.server_address[1]}/tone.aac", "proc": p}
    yield ctx
    ctx["proc"].terminate(); ctx["proc"].wait(10)


H = {"X-Requested-With": "chirp-bridge"}


def wait_for(fn, timeout=40):
    end = time.time() + timeout
    while time.time() < end:
        v = fn()
        if v:
            return v
        time.sleep(0.5)
    raise AssertionError("timed out")


def test_password_pairing_and_one_time_code(env):
    s = requests.Session(); b = env["base"]
    assert s.get(b + "/api/state").json()["setup_needed"]
    assert s.post(b + "/api/ui/setup", json={"password": "longenough"}).status_code == 403      # cross-site guard
    assert s.post(b + "/api/ui/setup", json={"password": "longenough"}, headers=H).status_code == 200
    assert requests.get(b + "/api/state").json()["authed"] is False                            # other browsers locked
    r = s.post(b + "/api/pair", json={"server_url": env["chirp"], "code": "SITE-bad"}, headers=H)
    assert r.status_code == 400 and "expired" in r.json()["error"]
    r = s.post(b + "/api/pair", json={"server_url": env["chirp"], "code": "SITE-good"}, headers=H)
    assert r.status_code == 200, r.text
    st = s.get(b + "/api/state").json()
    assert st["paired"] and st["bridge_name"] == "Test bridge" and st["cameras"] == []
    assert CHIRP["claims"][-1]["url"].startswith("http://127.0.0.1:")                          # Open bridge link
    path = os.path.join(env["data"], "bridge.json")
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600 and "longenough" not in open(path).read()
    env["s"] = s


def test_add_test_pause_edit_remove_camera(env):
    s, b = env["s"], env["base"]
    r = s.post(b + "/api/cameras", json={"name": "rtsp://u:p@1.2.3.4/x", "url": env["stream"]}, headers=H)
    assert r.status_code == 400 and "plain name" in r.json()["error"]
    r = s.post(b + "/api/cameras", json={"name": "Yard", "url": "rtsp://USER:PASSWORD@CAMERA-IP:554/stream1"}, headers=H)
    assert r.status_code == 400 and "example" in r.json()["error"]
    probe = s.post(b + "/api/probe", json={"url": env["stream"]}, headers=H).json()
    assert probe["ok"] and probe["codec"] == "aac" and probe["source_rate"] == 44100

    r = s.post(b + "/api/cameras", json={"name": "Yard", "url": env["stream"], "hours": "00:00-23:59"}, headers=H)
    assert r.status_code == 201, r.text
    cam_id = r.json()["id"]
    assert list(CHIRP["cameras"].values()) == ["Yard"]
    cam = wait_for(lambda: next((c for c in s.get(b + "/api/state").json()["cameras"]
                                 if c["id"] == cam_id and c["paired"] and c["state"] == "connected"), None))
    assert cam["codec"] == "aac" and cam["address"] == env["stream"] and cam["source"] == "page"
    assert CHIRP["pairs"][-1]["api_key"] == "chirp-cam-k1" and "url" not in json.dumps(CHIRP["pairs"][-1]).lower().replace("hostname", "")
    wait_for(lambda: CHIRP["beats"] > 0)                                                         # check-ins started

    assert s.patch(b + f"/api/cameras/{cam_id}", json={"paused": True}, headers=H).status_code == 200
    wait_for(lambda: next(c for c in s.get(b + "/api/state").json()["cameras"] if c["id"] == cam_id)["state"] == "paused", 15)
    r = s.patch(b + f"/api/cameras/{cam_id}", json={"name": "Back yard", "duty": "30/300"}, headers=H)
    assert r.status_code == 200, r.text
    assert CHIRP["renames"][-1] == ("k1", "Back yard")
    c = next(c for c in s.get(b + "/api/state").json()["cameras"] if c["id"] == cam_id)
    assert c["name"] == "Back yard" and c["duty"] == "30/300" and c["paused"] is True
    assert s.patch(b + f"/api/cameras/{cam_id}", json={"duty": "nonsense"}, headers=H).status_code == 400

    # survives a restart, with its address kept only on this machine
    env["proc"].terminate(); env["proc"].wait(10)
    env["proc"] = env["start"]()
    s2 = requests.Session()
    assert s2.post(b + "/api/ui/login", json={"password": "longenough"}, headers=H).status_code == 200
    c = next(c for c in s2.get(b + "/api/state").json()["cameras"] if c["id"] == cam_id)
    assert c["name"] == "Back yard" and c["paused"] is True
    stored = json.load(open(os.path.join(env["data"], "bridge.json")))
    assert stored["cameras"][0]["url"] == env["stream"]

    assert s2.delete(b + f"/api/cameras/{cam_id}", headers=H).status_code == 200
    assert CHIRP["deletes"] == ["k1"]
    assert s2.get(b + "/api/state").json()["cameras"] == []
    assert s2.delete(b + f"/api/cameras/{cam_id}", headers=H).status_code == 404
