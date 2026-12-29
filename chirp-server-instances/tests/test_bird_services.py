"""BirdNET-Go import and BirdWeather sharing."""
import io
import os
import sys
from datetime import datetime, timedelta

import httpx
import numpy as np
import pytest
import soundfile as sf

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _wav(seconds=3):
    buf = io.BytesIO()
    t = np.arange(seconds * 48000) / 48000
    sf.write(buf, (0.1 * np.sin(2 * np.pi * 3000 * t)).astype(np.float32), 48000, format="WAV")
    return buf.getvalue()


def _use(monkeypatch, module, handler):
    """Every httpx.Client the module opens talks to `handler`."""
    real = httpx.Client
    monkeypatch.setattr(module.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))


@pytest.fixture
def site(client):
    from app.database import SessionLocal
    from app.models import AppSettings, Device, Recording
    def clear():
        with SessionLocal() as db:
            s = db.query(AppSettings).first()
            for c in AppSettings.__table__.columns.keys():
                if c.startswith(("birdnetgo_", "birdweather_")):
                    setattr(s, c, None)
            for r in db.query(Recording).filter((Recording.birdnetgo_key.isnot(None)) | (Recording.id.like("share-%"))).all():
                db.delete(r)
            db.query(Device).filter((Device.birdnet_backend == "birdnetgo") | (Device.id.like("share-%"))).delete()
            db.commit()
    clear()
    yield client
    clear()


# ── BirdNET-Go ─────────────────────────────────────────────────────────

def _det(i, when, name="Blue Jay", conf=0.9, source="yard"):
    iso = when.isoformat() + "+00:00"
    return {"id": i, "timestamp": iso, "beginTime": iso, "endTime": iso, "commonName": name, "confidence": conf,
            "scientificName": "x", "source": {"id": source, "displayName": source.title()}}


def test_clean_url():
    from app.services.birdnetgo_sync import clean_url
    assert clean_url(" 192.168.1.20:8080/ui/dashboard ") == "http://192.168.1.20:8080"
    assert clean_url("https://birds.example.com/") == "https://birds.example.com"
    assert clean_url("") == ""
    for bad in ("ftp://x", "http://", "http://u:p@host", "http://host:notaport"):
        with pytest.raises(ValueError):
            clean_url(bad)


def test_birdnetgo_import(site, monkeypatch):
    monkeypatch.setenv("CHIRP_ALLOW_PRIVATE_TARGETS", "1")      # other tests add sites, which makes the server shared
    from app.database import SessionLocal
    from app.models import AppSettings, Device, Recording
    from app.services import birdnetgo_sync as g
    import app.api.recordings as recs
    monkeypatch.setattr(recs, "_process_manual_upload", lambda rid, *a: None)
    now = datetime.utcnow().replace(microsecond=0)
    rows = [_det(1, now - timedelta(hours=2)), _det(2, now - timedelta(hours=2) + timedelta(seconds=3), "Northern Cardinal", 0.95),
            _det(3, now - timedelta(hours=1), source="pond"), _det(4, now - timedelta(minutes=30)),
            _det(5, now - timedelta(seconds=20))]
    pending, asked = {4}, []

    def handler(req):
        p = req.url.path
        if p.endswith("/health"):
            return httpx.Response(200, json={"status": "healthy", "version": "20260823"})
        if p.endswith("/detections"):
            asked.append(dict(req.url.params))
            return httpx.Response(200, json={"data": list(reversed(rows)), "total": len(rows)})
        i = int(p.rsplit("/", 1)[1])
        return httpx.Response(503) if i in pending else httpx.Response(404) if i == 3 else httpx.Response(200, content=_wav())
    _use(monkeypatch, g, handler)

    assert site.put("/api/v1/settings", json={"birdnetgo_enabled": True, "birdnetgo_url": "127.0.0.1:8080/ui"}).status_code == 200
    assert site.get("/api/v1/settings").json()["birdnetgo_url"] == "http://127.0.0.1:8080"
    t = site.post("/api/v1/settings/birdnetgo/test").json()
    assert t["version"] == "20260823" and t["detections_last_day"] == 5 and t["sources"] == ["Pond", "Yard"]

    svc = g.BirdNETGoSyncService()
    assert svc.run_sync() == 1                         # 1 and 2 are one moment, 3 has no clip, 4 isn't written, 5 is too new
    assert "start_date" in asked[-1] and "end_date" in asked[-1]
    with SessionLocal() as db:
        r = db.query(Recording).filter(Recording.birdnetgo_key.isnot(None)).one()
        assert r.notes == "BirdNET-Go heard: Northern Cardinal (95%), Blue Jay (90%)"
        assert r.trigger_timestamp == now - timedelta(hours=2) and abs(r.duration_seconds - 3) < 0.1
        d = db.query(Device).filter(Device.id == r.device_id).one()
        assert d.name == "Yard" and d.birdnet_backend == "birdnetgo" and d.is_online()
        assert not db.query(AppSettings).first().birdnetgo_last_sync_error
    pending.clear()
    assert svc.run_sync() == 1 and svc.run_sync() == 0      # the late clip comes once


def test_birdnetgo_errors_are_shown(site, monkeypatch):
    monkeypatch.setenv("CHIRP_ALLOW_PRIVATE_TARGETS", "1")      # other tests add sites, which makes the server shared
    from app.services import birdnetgo_sync as g
    _use(monkeypatch, g, lambda req: httpx.Response(200, text="<html>router</html>"))
    assert site.put("/api/v1/settings", json={"birdnetgo_url": "not a host"}).status_code in (200, 422)
    site.put("/api/v1/settings", json={"birdnetgo_enabled": True, "birdnetgo_url": "http://127.0.0.1"})
    r = site.post("/api/v1/settings/birdnetgo/test")
    assert r.status_code == 502 and "isn't BirdNET-Go" in r.json()["detail"]
    assert g.BirdNETGoSyncService().run_sync() == 0
    assert "isn't BirdNET-Go" in site.get("/api/v1/settings").json()["birdnetgo_last_sync_error"]


def test_shared_server_cannot_reach_private_addresses(site, monkeypatch):
    from app.services import birdnetgo_sync as g, detection_outputs
    monkeypatch.setattr(detection_outputs, "shared_server", lambda: True)
    with pytest.raises(g.NotReachable, match="private network"):
        g.BirdNETGoSyncService().check("http://192.168.1.20:8080")


# ── Sharing to BirdWeather ─────────────────────────────────────────────

def _heard(rid, birds, device="share-pi", **kw):
    from app.config import settings
    from app.database import SessionLocal
    from app.models import Detection, Device, Recording
    wav = os.path.join(settings.recordings_dir, f"{rid}.wav")
    with open(wav, "wb") as f:
        f.write(_wav(6))
    t = datetime.utcnow()
    with SessionLocal() as db:
        if not db.query(Device).filter(Device.id == device).first():
            db.add(Device(id=device, name="Pi", hostname=device, api_key_id="k"))
        db.add(Recording(**{**dict(id=rid, filename=f"{rid}.wav", wav_path=wav, trigger_timestamp=t, duration_seconds=6,
                                   pre_roll_seconds=2.0, device_id=device, processing_status="done",
                                   created_at=t - timedelta(minutes=5)), **kw}))
        for n, sci, c, at in birds:
            db.add(Detection(recording_id=rid, common_name=n, scientific_name=sci, label=n, confidence=c,
                             start_time=at, end_time=at + 3, source="server"))
        db.commit()
    return t


class BW:
    """A stand-in BirdWeather that remembers what it was sent."""
    def __init__(self, fail_after=None, status=503):
        self.sounds, self.dets, self.fail_after, self.status = [], [], fail_after, status

    def __call__(self, req):
        import json
        p = req.url.path
        if "/stations/bad/" in p:
            return httpx.Response(404)
        if p.endswith("/stats"):
            return httpx.Response(200, json={"success": True, "detections": 7, "species": 3})
        if p.endswith("/soundscapes"):
            self.sounds.append((req.url.params["timestamp"], req.content))
            return httpx.Response(201, json={"success": True, "soundscape": {"id": 55}})
        if self.fail_after is not None and len(self.dets) >= self.fail_after:
            return httpx.Response(self.status)
        d = json.loads(req.content)
        if d["commonName"] == "Odd Bird":
            return httpx.Response(422, json={"success": False, "errors": {"species": ["must exist"]}})
        self.dets.append(d)
        return httpx.Response(201, json={"success": True})


def _on(site, **kw):
    from app.database import SessionLocal
    from app.models import AppSettings
    assert site.put("/api/v1/settings", json={"birdweather_upload_enabled": True, "birdweather_upload_token": "tok-share",
                                              **kw}).status_code == 200
    with SessionLocal() as db:      # as if it had been on for an hour
        s = db.query(AppSettings).first()
        assert s.birdweather_upload_since is not None
        s.birdweather_upload_since = datetime.utcnow() - timedelta(hours=1)
        db.commit()


JAY, ROBIN = ("Blue Jay", "Cyanocitta cristata", 0.9, 1.0), ("American Robin", "Turdus migratorius", 0.5, 2.0)


def test_share_detections_without_sound(site, monkeypatch):
    from app.services import birdweather_upload as b
    t = _heard("share-1", [JAY, ("Blue Jay", "Cyanocitta cristata", 0.8, 4.0), ROBIN, ("Odd Bird", "Avis mira", 0.9, 0.0),
                           ("Dog", "Dog", 0.95, 0.0)])
    _heard("share-walk", [JAY], is_live_session=True)
    _heard("share-old", [JAY], trigger_timestamp=datetime.utcnow() - timedelta(hours=3))
    _heard("share-gone", [JAY], deleted_at=datetime.utcnow())
    bw = BW()
    _use(monkeypatch, b, bw)
    _on(site)
    up = b.BirdWeatherUploader()
    assert up.run() == 1 and up.run() == 0                  # once, and only once
    assert not bw.sounds
    d = bw.dets[0]
    assert d["commonName"] == "Blue Jay" and d["confidence"] == 0.9 and "soundscapeId" not in d
    # 1 s into a file that starts 2 s before the trigger
    assert abs((datetime.fromisoformat(d["timestamp"]).replace(tzinfo=None) - (t - timedelta(seconds=1))).total_seconds()) < 0.01


def test_share_sound_resumes_without_duplicates(site, monkeypatch):
    from app.services import birdweather_upload as b
    _heard("share-2", [JAY, ("American Robin", "Turdus migratorius", 0.85, 2.0)])
    bw = BW(fail_after=1)
    _use(monkeypatch, b, bw)
    _on(site, birdweather_upload_audio=True)
    up = b.BirdWeatherUploader()
    up.run()
    assert "503" in site.get("/api/v1/settings").json()["birdweather_upload_last_error"]
    bw.fail_after = None
    up.run()
    assert len(bw.sounds) == 1 and bw.sounds[0][1][:4] == b"fLaC"
    assert [d["commonName"] for d in bw.dets] == ["Blue Jay", "American Robin"]
    assert all(d["soundscapeId"] == 55 for d in bw.dets) and bw.dets[1]["soundscapeStartTime"] == 2.0
    assert not site.get("/api/v1/settings").json()["birdweather_upload_last_error"]


def test_share_keeps_people_private_and_one_station(site, monkeypatch):
    from app.services import birdweather_upload as b
    _heard("share-3", [JAY, ("Human vocal", "Human vocal", 0.2, 0.0)])
    _heard("share-4", [JAY], device="share-cabin")
    _heard("share-5", [JAY], notes="Audio removed: people were talking.")
    bw = BW()
    _use(monkeypatch, b, bw)
    _on(site, birdweather_upload_audio=True, birdweather_upload_device_id="share-pi")
    assert b.BirdWeatherUploader().run() == 2 and not bw.sounds


def test_share_settings(site, monkeypatch):
    from app.services import birdweather_upload as b
    _use(monkeypatch, b, BW())
    assert site.post("/api/v1/settings/birdweather/share-test").status_code == 400
    _on(site)
    assert site.post("/api/v1/settings/birdweather/share-test").json() == {"ok": True, "detections": 7, "species": 3}
    assert "tok-share" not in site.get("/api/v1/settings").text
    # The same station can't be both imported and shared to.
    assert site.put("/api/v1/settings", json={"birdweather_token": "tok-share"}).status_code == 422
    site.put("/api/v1/settings", json={"birdweather_upload_token": "bad"})
    r = site.post("/api/v1/settings/birdweather/share-test")
    assert r.status_code == 502 and "token" in r.json()["detail"]
