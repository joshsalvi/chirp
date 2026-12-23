"""Chirp Network Bridge page: one-time code → bridge key → it adds its own cameras."""
import datetime

PAIR = {"hostname": "bridge-host", "platform": "Chirp Bridge (network camera)", "mic_count": 1,
        "birdnet_backend": "bridge", "device_version": "bridge 0.7.0"}


def _code(client, name="Garage bridge"):
    r = client.post("/api/v1/devices/bridge-code", json={"name": name})
    assert r.status_code == 201, r.text
    return r.json()


def test_bridge_pairs_once_and_manages_its_cameras(client):
    d = _code(client)
    assert d["name"] == "Garage bridge" and d["code"] and d["expires_at"].endswith("Z")
    assert client.get(f"/install/{d['code']}").status_code == 410           # never a Pi script with the bridge key
    r = client.post("/api/v1/bridge/claim", json={"code": d["code"], "url": "http://192.168.1.224:8095", "version": "0.7.0"})
    assert r.status_code == 200, r.text
    key = r.json()["key"]
    assert key.startswith("chirpb-")
    assert client.post("/api/v1/bridge/claim", json={"code": d["code"]}).status_code == 404   # one time only
    H = {"X-API-Key": key}

    # bridge key is not a station key
    assert client.post("/api/v1/devices/pair", json={**PAIR, "api_key": key, "name": "x"}).status_code == 401

    cam = client.post("/api/v1/bridge/cameras", json={"name": "Back yard"}, headers=H)
    assert cam.status_code == 201, cam.text
    cam = cam.json()
    assert client.post("/api/v1/bridge/cameras", json={"name": "rtsp://u:p@10.0.0.2/s"}, headers=H).status_code == 400
    p = client.post("/api/v1/devices/pair", json={**PAIR, "api_key": cam["key"], "name": "Back yard"})
    assert p.status_code < 300, p.text
    dev_id = p.json()["device_id"]

    me = client.get("/api/v1/bridge/me", headers=H).json()
    assert [c["name"] for c in me["cameras"]] == ["Back yard"] and me["cameras"][0]["device_id"] == dev_id
    listed = {x["id"]: x for x in client.get("/api/v1/devices").json()}
    assert listed[dev_id]["bridge_url"] == "http://192.168.1.224:8095" and listed[dev_id]["bridge_name"] == "Garage bridge"

    assert client.post("/api/v1/bridge/heartbeat", json={"url": "javascript:alert(1)", "version": "0.7.1"}, headers=H).json()["ok"]
    assert client.get("/api/v1/devices").json() and \
        {x["id"]: x for x in client.get("/api/v1/devices").json()}[dev_id]["bridge_url"] is None      # bad address dropped
    client.post("/api/v1/bridge/heartbeat", json={"url": "http://192.168.1.224:8095"}, headers=H)

    r = client.patch(f"/api/v1/bridge/cameras/{cam['key_id']}", json={"name": "Back fence"}, headers=H)
    assert r.json()["name"] == "Back fence"
    assert {x["id"]: x for x in client.get("/api/v1/devices").json()}[dev_id]["name"] == "Back fence"

    bridges = client.get("/api/v1/bridges").json()
    mine = [b for b in bridges if b["id"] == d["bridge_id"]][0]
    assert mine["paired"] and mine["cameras"] == 1 and mine["version"] == "0.7.1"

    assert client.delete(f"/api/v1/bridge/cameras/{cam['key_id']}", headers=H).status_code == 204
    assert dev_id not in {x["id"] for x in client.get("/api/v1/devices").json()}
    assert client.post("/api/v1/devices/pair", json={**PAIR, "api_key": cam["key"], "name": "Back"}).status_code == 401   # revoked

    assert client.delete(f"/api/v1/bridges/{d['bridge_id']}").status_code == 204
    assert client.get("/api/v1/bridge/me", headers=H).status_code == 401


def test_other_bridges_cameras_are_off_limits_and_codes_expire(client):
    from app.database import SessionLocal
    from app.models import AppSettings
    a, b = _code(client, "A"), _code(client, "B")
    ka = client.post("/api/v1/bridge/claim", json={"code": a["code"]}).json()["key"]
    kb = client.post("/api/v1/bridge/claim", json={"code": b["code"]}).json()["key"]
    cam = client.post("/api/v1/bridge/cameras", json={"name": "A cam"}, headers={"X-API-Key": ka}).json()
    assert client.delete(f"/api/v1/bridge/cameras/{cam['key_id']}", headers={"X-API-Key": kb}).status_code == 404
    assert client.get("/api/v1/bridge/me", headers={"X-API-Key": "chirpb-nope"}).status_code == 401
    old = _code(client, "Old")
    db = SessionLocal(); s = db.query(AppSettings).first()
    s.device_api_keys = [{**k, "setup_expires": datetime.datetime(2020, 1, 1).isoformat()} if k["id"] == old["bridge_id"] else k
                         for k in s.device_api_keys]
    db.commit(); db.close()
    assert client.post("/api/v1/bridge/claim", json={"code": old["code"]}).status_code == 404
    assert old["bridge_id"] not in {b["id"] for b in client.get("/api/v1/bridges").json()}      # expired unused: cleaned up
    for x in (a, b, old):
        client.delete(f"/api/v1/bridges/{x['bridge_id']}")
    client.delete(f"/api/v1/bridge/cameras/{cam['key_id']}", headers={"X-API-Key": ka})
