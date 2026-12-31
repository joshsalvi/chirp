"""Station updates, rollback, network setup, and who may use them."""
import hashlib
import importlib.util
import io
import subprocess
import tarfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def pi(client):
    """A paired station on 1.5.0, with its key."""
    from app.database import SessionLocal
    from app.models import Device
    code = client.post("/api/v1/devices/setup-code", json={"name": "Test Pi"}).json()
    key = next(k for k in client.get("/api/v1/settings/device-keys").json() if k["id"] == code["key_id"])["key"]
    r = client.post("/api/v1/devices/pair", json={"api_key": key, "name": "Test Pi", "hostname": "pi", "platform": "Raspberry Pi 5",
                                                  "device_version": "1.5.0", "mic_count": 1})
    assert r.status_code == 201, r.text
    did = r.json()["device_id"]

    def beat(**kw):
        r = client.post(f"/api/v1/devices/{did}/heartbeat", json={"config_applied_version": 0, **kw}, headers={"X-API-Key": key})
        assert r.status_code == 200, r.text
        return r.json()["update"]
    yield did, key, beat
    with SessionLocal() as db:
        db.query(Device).filter(Device.id == did).delete()
        db.commit()


@pytest.fixture
def three(monkeypatch, tmp_path):
    """A server that has 1.5.0, 1.5.1 and 1.6.0."""
    from app.services import station_updates as u
    es = []
    for v in ("1.6.0", "1.5.1", "1.5.0"):
        p = tmp_path / f"{v}.tar.gz"
        p.write_bytes(v.encode())
        es.append({"version": v, "file": p.name, "path": str(p), "sha256": hashlib.sha256(v.encode()).hexdigest(), "size": 5})
    monkeypatch.setattr(u, "versions", lambda: es)
    return u


def test_asked_for_update_and_rollback(client, pi, three):
    did, key, beat = pi
    assert beat(device_version="1.5.0") is None
    assert client.post(f"/api/v1/stations/{did}/update", json={}).json()["how"] == "check-in"
    o = beat(device_version="1.5.0")
    assert o["version"] == "1.6.0" and o["retry"] is True
    r = client.get(f"/api/v1/devices/{did}/package/1.6.0", headers={"X-API-Key": key})
    assert hashlib.sha256(r.content).hexdigest() == o["sha256"]
    assert client.get(f"/api/v1/devices/{did}/package/1.6.0", headers={"X-API-Key": "nope"}).status_code == 401
    assert beat(device_version="1.6.0", update_status={"state": "ok"}) is None
    s = client.get("/api/v1/stations/updates").json()["stations"][did]
    assert s["current"] == "1.6.0" and not s["available"] and s["older"] == ["1.5.1", "1.5.0"] and s["status"] is None
    # Going back turns auto-update off, or it would return to the newest.
    client.put(f"/api/v1/stations/{did}/auto-update", json={"enabled": True})
    client.post(f"/api/v1/stations/{did}/update", json={"version": "1.5.1"})
    assert beat(device_version="1.6.0")["version"] == "1.5.1"
    assert client.get("/api/v1/stations/updates").json()["stations"][did]["auto"] is False


def test_a_failed_update_isnt_offered_again(client, pi, three):
    did, _, beat = pi
    client.post(f"/api/v1/stations/{did}/update", json={})
    assert beat(device_version="1.5.0")["version"] == "1.6.0"
    bad = {"state": "rolled_back", "from": "1.5.0", "to": "1.6.0", "error": "1.6.0 didn't start."}
    assert beat(device_version="1.5.0", update_status=bad) is None
    assert client.get("/api/v1/stations/updates").json()["stations"][did]["status"]["error"] == "1.6.0 didn't start."
    client.post(f"/api/v1/stations/{did}/update", json={})          # Try again
    assert beat(device_version="1.5.0", update_status=bad)["retry"] is True


def test_auto_update_waits_for_the_afternoon(three):
    class D:
        api_key_id, platform, source_status, device_version = "k", "Raspberry Pi 5", None, "1.5.0"
        auto_update, update_target, update_retry, update_status = True, None, False, None
    at = lambda h: datetime(2026, 5, 1, h, tzinfo=ZoneInfo("America/New_York"))
    assert three.offer(D, "America/New_York", at(6)) is None
    assert three.offer(D, "America/New_York", at(13))["version"] == "1.6.0"
    D.update_status = {"state": "failed", "to": "1.6.0"}
    assert three.offer(D, "America/New_York", at(13)) is None


def test_feeders_and_cameras_get_no_updates(three):
    class D:
        api_key_id, platform, source_status, device_version = "k", "Haikubox", None, None
    assert three.summary(D) is None


def test_old_station_gets_a_command_that_keeps_its_key(client, pi):
    did, key, beat = pi
    beat(device_version="1.4.7")
    r = client.post(f"/api/v1/stations/{did}/update", json={"version": "1.5.0"})
    assert r.status_code == 409 and "one-line command" in r.json()["detail"]
    cmd = client.post(f"/api/v1/stations/{did}/update-command", json={}).json()["command"]
    text = client.get("/install/" + cmd.split("/install/")[1].split(" ")[0]).text
    assert f"KEY='{key}'" in text and subprocess.run(["bash", "-n"], input=text, text=True).returncode == 0


def test_package_matches_the_station_code(client):
    """Run scripts/build-station-package.py after changing chirp-device."""
    if not (ROOT / "chirp-device" / "chirp_guard.py").exists():
        pytest.skip("station code isn't next to the server here")
    spec = importlib.util.spec_from_file_location("pack", ROOT / "scripts" / "build-station-package.py")
    pack = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pack)
    from app.services import station_updates as u
    entry = next(e for e in u._index(u.BUNDLED) if e["version"] == (ROOT / "chirp-device" / "VERSION").read_text().strip())
    data = (u.BUNDLED / entry["file"]).read_bytes()
    names = lambda b: {m.name: hashlib.sha256(tarfile.open(fileobj=io.BytesIO(b)).extractfile(m.name).read()).hexdigest()
                       for m in tarfile.open(fileobj=io.BytesIO(b)).getmembers()}
    assert names(data) == names(pack.build()), "the package is out of date"
    assert hashlib.sha256(data).hexdigest() == entry["sha256"] and "config.yaml" not in names(data)
    code = client.post("/api/v1/devices/setup-code", json={"name": "P"}).json()["code"]
    assert client.get(f"/install/{code}/package").content == data
    assert client.get("/install/nope/package").status_code == 410


def test_network_tools_need_a_sign_in(client):
    from app.database import SessionLocal
    from app.models import AppSettings
    from app.cache import settings_cache

    def auth(on):
        with SessionLocal() as db:
            db.query(AppSettings).first().auth_enabled = on
            db.commit()
        settings_cache.set("auth_enabled", on)
    auth(True)
    try:
        for m, p, b in (("GET", "/api/v1/devices/discover?timeout=1", None), ("GET", "/api/v1/stations/find", None),
                        ("POST", "/api/v1/devices/push-credentials", {"ip": "192.168.1.2", "server_url": "http://x"}),
                        ("POST", "/api/v1/stations/install", {"ip": "192.168.1.2", "username": "a", "password": "b"}),
                        ("GET", "/api/v1/devices/x/config-status", None), ("GET", "/api/v1/devices/x/config-profile", None),
                        ("POST", "/api/v1/devices/x/setup-ssh-key", {"ssh_password": "x"})):
            assert client.request(m, p, json=b).status_code == 401, p
    finally:
        auth(False)


def test_install_refuses_addresses_off_the_network(client, monkeypatch):
    from app.api import stations
    monkeypatch.setattr(stations, "_runs_the_server", lambda request: True, raising=False)   # other tests add sites and users
    for ip in ("8.8.8.8", "127.0.0.1", "169.254.1.1", "example.com"):
        r = client.post("/api/v1/stations/install", json={"ip": ip, "username": "pi", "password": "x"})
        assert r.status_code == 400, ip


def test_reads_the_setup_log():
    from app.services import station_install as si
    job = {"state": "running", "step": 0, "steps": 4, "label": "", "error": None, "lines": []}
    si.read_log(job, "\n\x1b[1;32m== 2/4 Installing (10-20 minutes)\x1b[0m\nGet:1 http://deb\n")
    assert (job["step"], job["label"]) == (2, "Installing (10-20 minutes)")
    si.read_log(job, "== 4/4 Starting the station\nThe service didn't start.\nCHIRP-FAILED\n")
    assert job["state"] == "failed" and job["error"] == "The service didn't start."


# ── A new Pi set up through a station on the same network ───────────────────
SECRET = "A" * 344


def _answer(client, did, key, task, **body):
    return client.post(f"/api/v1/devices/{did}/task/{task}", json=body, headers={"X-API-Key": key})


def _keys(client):
    return {k["id"] for k in client.get("/api/v1/settings/device-keys").json()}


def _task(client, did, key):
    r = client.post(f"/api/v1/devices/{did}/heartbeat", json={"config_applied_version": 0, "device_version": "1.6.0"}, headers={"X-API-Key": key})
    return r.json()["task"]


def test_only_new_enough_stations_help(client, pi):
    did, key, beat = pi
    beat(device_version="1.5.0")
    assert client.get("/api/v1/stations/network").json()["helpers"] == []
    assert client.post(f"/api/v1/stations/{did}/find").status_code == 409
    beat(device_version="1.6.0")
    assert [h["id"] for h in client.get("/api/v1/stations/network").json()["helpers"]] == [did]


def test_setup_through_a_station(client, pi):
    did, key, _ = pi
    assert _task(client, did, key) is None
    find = client.post(f"/api/v1/stations/{did}/find").json()
    sent = _task(client, did, key)
    assert sent == {"id": find["id"], "kind": "find"} and _task(client, did, key) == sent      # until it's answered
    assert _answer(client, did, "wrong", find["id"], state="done").status_code == 401
    _answer(client, did, key, find["id"], state="done", public_key="PUB", found=[{"ip": "192.168.1.60", "hostname": "raspberrypi", "ssh": True}])
    t = client.get(f"/api/v1/stations/tasks/{find['id']}").json()
    assert t["state"] == "done" and t["public_key"] == "PUB" and t["found"][0]["ip"] == "192.168.1.60"
    assert _task(client, did, key) is None

    before = _keys(client)
    body = {"ip": "192.168.1.60", "username": "pi", "secret": SECRET, "name": "Garden"}
    assert client.post(f"/api/v1/stations/{did}/install", json={**body, "ip": "8.8.8.8"}).status_code == 400
    assert client.post(f"/api/v1/stations/{did}/install", json={**body, "secret": "plain password"}).status_code == 400
    j = client.post(f"/api/v1/stations/{did}/install", json=body).json()
    assert "secret" not in j and "files" not in j and j["key_id"] in _keys(client) - before
    sent = _task(client, did, key)
    assert sent["secret"] == SECRET and set(sent["files"]) == {"run.sh", "start.sh"}
    assert client.post(f"/api/v1/stations/{did}/find").status_code == 409                       # one at a time
    _answer(client, did, key, j["id"], state="running", started=True, log="== 2/4 Installing (10-20 minutes)\n")
    t = client.get(f"/api/v1/stations/tasks/{j['id']}").json()
    assert (t["state"], t["step"], t["label"]) == ("running", 2, "Installing (10-20 minutes)")
    from app.services import station_helper
    assert station_helper._tasks[j["id"]]["send"] == {}                                         # the secret is gone
    _answer(client, did, key, j["id"], state="running", started=True, log="== 4/4 Starting the station\nCHIRP-DONE\n")
    assert client.get(f"/api/v1/stations/tasks/{j['id']}").json()["state"] == "done"
    assert j["key_id"] in _keys(client)


def test_a_wrong_password_leaves_no_key_behind(client, pi):
    did, key, _ = pi
    _task(client, did, key)
    before = _keys(client)
    j = client.post(f"/api/v1/stations/{did}/install", json={"ip": "192.168.1.60", "username": "pi", "secret": SECRET}).json()
    _answer(client, did, key, j["id"], state="failed", error="The Pi didn't accept that username and password.")
    t = client.get(f"/api/v1/stations/tasks/{j['id']}").json()
    assert t["state"] == "failed" and "didn't accept" in t["error"] and _keys(client) == before


def test_a_silent_station_is_reported(client, pi):
    from app.services import station_helper
    did, key, _ = pi
    _task(client, did, key)
    t = client.post(f"/api/v1/stations/{did}/find").json()
    station_helper._tasks[t["id"]]["asked"] -= station_helper.ANSWER_SECONDS + 1
    assert _task(client, did, key) is None
    assert "didn't answer" in client.get(f"/api/v1/stations/tasks/{t['id']}").json()["error"]


def test_pi_scan(monkeypatch):
    """A newer board, one with an unknown card, a Pi without SSH, and a NAS."""
    from app.services import pi_scan
    copies = {(ROOT / p / "pi_scan.py").read_text() for p in ("chirp-device/chirp", "chirp-server/app/services", "chirp-server-instances/app/services")
              if (ROOT / p).is_dir()}
    assert len(copies) == 1
    said = {"192.168.1.250": "SSH-2.0-OpenSSH_10.0p2 Debian-7+deb13u4", "192.168.1.60": "SSH-2.0-OpenSSH_10.0p2 Debian-7", "192.168.1.9": "SSH-2.0-OpenSSH_10.6"}
    monkeypatch.setattr(pi_scan, "greeting", lambda ip, port=22, timeout=1: said.get(ip, ""))
    monkeypatch.setattr(pi_scan, "neighbours", lambda: {"192.168.1.250": "98:fe:54:af:de:9b", "192.168.1.61": "2c:cf:67:00:00:01", "192.168.1.9": "00:11:22:33:44:55"})
    monkeypatch.setattr(pi_scan, "name_of", lambda ip: None)
    r = {d["ip"]: (d["ssh"], d["sure"]) for d in pi_scan.find_pis("192.168.1.5")}
    assert r == {"192.168.1.250": (True, True), "192.168.1.61": (False, True), "192.168.1.60": (True, False)}
