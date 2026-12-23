"""Add a station: one setup code and one command; /install/<code> returns
the script with this server's address and a new key, for 24 hours."""
import datetime
import subprocess


def test_code_command_and_script(client):
    r = client.post("/api/v1/devices/setup-code", json={"name": "Garden Pi'; rm -rf /"})
    assert r.status_code == 201, r.text
    d = r.json()
    assert d["name"] == "Garden Pi rm -rf"                     # quotes and slashes dropped
    assert d["command"] == f"curl -fsSL {d['server']}/install/{d['code']} | bash"
    s = client.get(f"/install/{d['code']}")
    assert s.status_code == 200 and s.headers["cache-control"] == "no-store"
    text = s.text
    assert text.startswith("#!/usr/bin/env bash") and "tools/set_server.py" in text
    assert f"SERVER='{d['server']}'" in text
    keys = client.get("/api/v1/settings/device-keys").json()
    key = [k for k in keys if k["id"] == d["key_id"]][0]["key"]
    assert f"KEY='{key}'" in text and key.startswith("chirp-")
    assert subprocess.run(["bash", "-n"], input=text, text=True).returncode == 0   # parses


def test_expired_or_unknown_code(client):
    from app.database import SessionLocal
    from app.models import AppSettings
    d = client.post("/api/v1/devices/setup-code", json={"name": "Old"}).json()
    db = SessionLocal()
    s = db.query(AppSettings).first()
    s.device_api_keys = [{**k, "setup_expires": (datetime.datetime(2020, 1, 1)).isoformat()} if k["id"] == d["key_id"] else k
                         for k in s.device_api_keys]
    db.commit(); db.close()
    r = client.get(f"/install/{d['code']}")
    assert r.status_code == 410 and "Add a station" in r.text and "chirp-" not in r.text
    assert client.get("/install/nothing-here").status_code == 410


def test_server_address_with_quote_is_refused(client):
    d = client.post("/api/v1/devices/setup-code", json={"name": "Q"}).json()
    r = client.get(f"/install/{d['code']}", headers={"x-forwarded-host": "evil'host"})
    assert r.status_code == 400


def test_key_list_shows_script_fetched(client):
    d = client.post("/api/v1/devices/setup-code", json={"name": "Fetch"}).json()
    k = lambda: [x for x in client.get("/api/v1/settings/device-keys").json() if x["id"] == d["key_id"]][0]
    assert k()["setup_fetched_at"] is None
    client.get(f"/install/{d['code']}")
    assert k()["setup_fetched_at"]


def test_camera_key_refuses_a_stream_address_as_name(client):
    for name in ("rtsp://abode:secret@192.168.1.224:8554/abode_x", "abode:secret@192.168.1.224"):
        r = client.post("/api/v1/devices/camera-key", json={"name": name})
        assert r.status_code == 400 and "stream address" in r.json()["detail"]
    r = client.post("/api/v1/devices/camera-key", json={"name": "Iota camera"})
    assert r.status_code == 201 and r.json()["name"] == "Iota camera"
