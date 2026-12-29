"""Pause one Bird Buddy feeder or Haikubox from the Devices page."""
import uuid


def test_pause_and_resume_third_party_devices(client):
    from app.database import SessionLocal
    from app.models import Device
    db = SessionLocal()
    tag = uuid.uuid4().hex[:8]
    bb = Device(name="Zq Feeder", bird_buddy_feeder_id=f"feeder-{tag}", platform="Bird Buddy", birdnet_backend="birdbuddy")
    hb = Device(name="Zq Haikubox", hostname=f"haikubox:SER{tag}", platform="Haikubox", birdnet_backend="haikubox")
    pi = Device(name="Zq Pi", hostname=f"pi-{tag}")
    db.add_all([bb, hb, pi]); db.commit()
    try:
        assert client.post(f"/api/v1/devices/{pi.id}/sync", json={"enabled": False}).status_code == 400
        assert client.post("/api/v1/devices/nope/sync", json={"enabled": False}).status_code == 404
        r = client.post(f"/api/v1/devices/{bb.id}/sync", json={"enabled": False})
        assert r.status_code == 200 and r.json()["sync_paused"] is True
        listed = {d["id"]: d for d in client.get("/api/v1/devices").json()}
        assert listed[bb.id]["sync_paused"] is True and listed[pi.id]["sync_paused"] in (False, None)

        from app.services.haikubox_sync import HaikuboxSyncService
        svc = HaikuboxSyncService.__new__(HaikuboxSyncService)
        assert svc._paused(f"SER{tag}") is False
        assert client.post(f"/api/v1/devices/{hb.id}/sync", json={"enabled": False}).json()["sync_paused"] is True
        assert svc._paused(f"SER{tag}") is True
        assert client.post(f"/api/v1/devices/{hb.id}/sync", json={"enabled": True}).json()["sync_paused"] is False
        assert svc._paused(f"SER{tag}") is False
    finally:
        for d in (bb, hb, pi):
            db.delete(db.merge(d))
        db.commit(); db.close()


def test_renamed_devices_keep_their_name(client):
    from app.database import SessionLocal
    from app.models import AppSettings, Device
    from app.services.bird_buddy_sync import BirdBuddySyncService
    from app.services.haikubox_sync import HaikuboxSyncService
    db = SessionLocal()
    tag = uuid.uuid4().hex[:8]
    bb = BirdBuddySyncService._ensure_virtual_device(BirdBuddySyncService(), db, f"feeder-{tag}", "Feeder")
    hb = HaikuboxSyncService._ensure_virtual_device(HaikuboxSyncService(), db, f"SER{tag}", "Haikubox")
    db.commit()
    try:
        for d in (bb, hb):
            assert client.patch(f"/api/v1/devices/{d.id}", json={"name": "Back fence"}).status_code == 200
        db.expire_all()
        BirdBuddySyncService()._ensure_virtual_device(db, f"feeder-{tag}", "Feeder")
        HaikuboxSyncService()._ensure_virtual_device(db, f"SER{tag}", "Haikubox")
        db.commit()
        assert (bb.name, hb.name) == ("Back fence", "Back fence")
    finally:
        db.query(AppSettings).filter(AppSettings.id == 1).first().haikubox_device_id = None
        db.delete(bb); db.delete(hb); db.commit(); db.close()
