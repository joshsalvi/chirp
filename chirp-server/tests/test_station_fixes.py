"""Why a station isn't listening, its SSH login, Tailscale, and deleting it."""
from datetime import datetime

import pytest

from tests.test_stations import pi, three  # noqa: F401


def _row(client, did):
    return next(d for d in client.get("/api/v1/devices").json() if d["id"] == did)


def test_problem_shows_and_clears(client, pi):  # noqa: F811
    did, _, beat = pi
    beat(problem="no_microphone", mic_count=0, mic_names=[], device_version="1.6.2")
    r = _row(client, did)
    assert r["problem"] == "no_microphone" and r["mic_count"] == 0
    beat(problem="", mic_count=1, mic_names=["USB Mic"])
    r = _row(client, did)
    assert r["problem"] is None and r["mic_names"] == ["USB Mic"]


def test_ssh_login_leaves_the_settings(client, pi):  # noqa: F811
    did, key, beat = pi
    from app.api.devices import move_logins_out_of_config
    from app.database import SessionLocal
    from app.models import Device
    with SessionLocal() as db:
        d = db.get(Device, did)
        d.managed_config = {**(d.managed_config or {}), "ssh_user": "josh", "ssh_password": "hunter2"}
        db.commit()
        assert move_logins_out_of_config(db) >= 1 and move_logins_out_of_config(db) == 0
        db.refresh(d)
        assert (d.ssh_username, d.ssh_password) == ("josh", "hunter2")
    assert "hunter2" not in client.get("/api/v1/devices").text
    assert _row(client, did)["ssh_password_set"] is True
    # An older app still sends it with the settings.
    r = client.put(f"/api/v1/devices/{did}/managed-config", json={"config": {"audio": {}, "ssh_password": "newer"}})
    assert r.status_code == 200 and "newer" not in r.text
    assert "newer" not in client.get(f"/api/v1/devices/{did}/config", headers={"X-API-Key": key}).text


def _beat(client, did, key, **kw):
    return client.post(f"/api/v1/devices/{did}/heartbeat", json={"config_applied_version": 0, **kw}, headers={"X-API-Key": key}).json()


def test_tailscale_with_a_pasted_key(client, pi):  # noqa: F811
    did, key, _ = pi
    url = f"/api/v1/stations/{did}/tailnet"
    assert client.post(url, json={"auth_key": "tskey-abc"}).status_code == 409        # 1.5.0 can't
    assert _beat(client, did, key, device_version="1.6.2")["tailnet"] is None
    assert client.post(url, json={}).status_code == 400
    assert client.post(url, json={"auth_key": "a b"}).status_code == 400
    assert client.post(url, json={"auth_key": "tskey-abc", "login_server": "https://hs.example/"}).json()["waiting"] is True
    assert _beat(client, did, key)["tailnet"] == {"auth_key": "tskey-abc", "login_server": "https://hs.example"}
    assert _beat(client, did, key)["tailnet"] is None                                  # once
    _beat(client, did, key, tailscale_error="expired key")
    assert client.get(url).json()["error"] == "expired key"
    _beat(client, did, key, tailscale_ip="100.64.0.7")
    s = client.get(url).json()
    assert s["ip"] == "100.64.0.7" and not s["error"] and not s["waiting"]


def test_tailscale_by_itself(client, monkeypatch):
    from app.services import tailnet
    made = []
    from app.api import stations
    monkeypatch.setattr(stations, "_runs_the_server", lambda r: True)
    monkeypatch.setattr(tailnet, "automatic", lambda: True)
    import sys
    import types
    fake = types.SimpleNamespace(can_make_keys=lambda: True, make_key=lambda: made.append(1) or {"auth_key": "one", "login_server": "https://hs"})
    monkeypatch.setitem(sys.modules, "app.services.headscale_admin_client", fake)
    import app.services as pkg
    monkeypatch.setattr(pkg, "headscale_admin_client", fake, raising=False)
    code = client.post("/api/v1/devices/setup-code", json={"name": "New Pi"}).json()
    key = next(k for k in client.get("/api/v1/settings/device-keys").json() if k["id"] == code["key_id"])["key"]
    did = client.post("/api/v1/devices/pair", json={"api_key": key, "platform": "Raspberry Pi 5", "device_version": "1.6.2"}).json()["device_id"]
    assert _beat(client, did, key)["tailnet"] == {"auth_key": "one", "login_server": "https://hs"}
    assert _beat(client, did, key)["tailnet"] is None and len(made) == 1
    client.delete(f"/api/v1/devices/{did}")


def test_other_sites_never_get_this_servers_network(client, monkeypatch):
    from app.api import stations
    from app.services import tailnet
    monkeypatch.setattr(tailnet, "automatic", lambda: True)
    monkeypatch.setattr(stations, "_runs_the_server", lambda r: False)
    code = client.post("/api/v1/devices/setup-code", json={"name": "Their Pi"}).json()
    key = next(k for k in client.get("/api/v1/settings/device-keys").json() if k["id"] == code["key_id"])["key"]
    did = client.post("/api/v1/devices/pair", json={"api_key": key, "platform": "Raspberry Pi 5", "device_version": "1.6.2"}).json()["device_id"]
    assert _beat(client, did, key)["tailnet"] is None
    assert client.post(f"/api/v1/stations/{did}/tailnet", json={}).status_code == 400
    assert client.get(f"/api/v1/stations/{did}/tailnet").json()["automatic"] is False
    client.delete(f"/api/v1/devices/{did}")


def test_delete_then_pair_again(client, pi):  # noqa: F811
    did, key, _ = pi
    from app.database import SessionLocal
    from app.models import Recording
    with SessionLocal() as db:
        db.add(Recording(id="keep-me", filename="k.wav", wav_path="/tmp/k.wav", trigger_timestamp=datetime.utcnow(), duration_seconds=3.0, device_id=did))
        db.commit()
    assert client.delete(f"/api/v1/devices/{did}").status_code == 204
    with SessionLocal() as db:
        r = db.get(Recording, "keep-me")
        assert r is not None
        db.delete(r); db.commit()
    # Its old key is dead; a new setup code brings the same Pi back.
    assert client.post("/api/v1/devices/pair", json={"api_key": key, "hostname": "pi"}).status_code in (401, 403)
    code = client.post("/api/v1/devices/setup-code", json={"name": "Back again"}).json()
    new = next(k for k in client.get("/api/v1/settings/device-keys").json() if k["id"] == code["key_id"])["key"]
    r = client.post("/api/v1/devices/pair", json={"api_key": new, "hostname": "pi", "name": "Back again", "platform": "Raspberry Pi 5"})
    assert r.status_code == 201 and r.json()["device_id"] != did
    client.delete(f"/api/v1/devices/{r.json()['device_id']}")
