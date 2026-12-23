"""Virtual Stations milestone 1: a Chirp Network Bridge camera pairs and
uploads like a station, using the bridge's own payloads."""
import json
import sys
import uuid
from pathlib import Path

import numpy as np

BRIDGE = Path(__file__).resolve().parents[2] / "chirp-bridge"


def test_bridge_camera_pairs_and_uploads(client, monkeypatch):
    if not BRIDGE.exists():
        import pytest
        pytest.skip("chirp-bridge not alongside")
    sys.path.insert(0, str(BRIDGE))
    from chirp_bridge.bridge import CameraStation, GateSettings, RATE, wav_bytes
    from app.database import SessionLocal
    from app.models import AppSettings, Device, Recording

    key = "bridge-test-" + uuid.uuid4().hex
    db = SessionLocal()
    s = db.query(AppSettings).filter(AppSettings.id == 1).first()
    s.device_api_keys = list(s.device_api_keys or []) + [{"id": "kb1", "key": key, "name": "Backyard camera"}]
    s.server_reanalyze_on_upload = False          # no BirdNET in tests
    db.commit()

    st = CameraStation({"name": "Backyard camera", "url": "rtsp://cam/s1", "api_key": key}, "http://testserver", GateSettings())
    calls = {}

    def post(url, json=None, files=None, data=None, headers=None, **kw):     # route the bridge's requests into the app
        path = url.replace("http://testserver", "")
        if files:
            r = client.post(path, files={"file": files["file"]}, data=data, headers=headers)
        else:
            r = client.post(path, json=json, headers=headers)
        calls[path] = r
        return r

    import requests
    monkeypatch.setattr(requests, "post", post)
    try:
        st.pair()
        audio = (0.2 * np.sin(2 * np.pi * 4000 * np.arange(RATE * 6) / RATE)).astype(np.float32)
        st._send(audio, 1_766_400_000.0)
        assert st.uploaded == 1, calls
        r = calls["/api/v1/recordings/upload"]
        assert r.status_code < 300, r.text
        dev = db.query(Device).filter(Device.api_key_id == "kb1").first()
        assert dev and dev.name == "Backyard camera" and dev.platform.startswith("Chirp Bridge")
        assert dev.birdnet_backend == "bridge" and st.device_id == dev.id
        st.level_dbfs = -42.5
        st.probe_info = {"codec": "pcm_mulaw", "source_rate": 8000, "advice": ["8 kHz voice audio"]}
        st.heartbeat()
        db.expire_all()
        dev = db.query(Device).filter(Device.api_key_id == "kb1").first()
        ss = dev.source_status
        assert ss["level_dbfs"] == -42.5 and ss["codec"] == "pcm_mulaw" and "url" not in ss    # stream address stays home
        rec = db.query(Recording).filter(Recording.device_id == dev.id).order_by(Recording.trigger_timestamp.desc()).first()
        assert rec and rec.channels == 1 and abs(rec.duration_seconds - 6.0) < 0.05
        import soundfile as sf
        assert np.abs(sf.read(rec.wav_path)[0]).max() > 0.1          # no speech: audio kept

        st.upload_format = "flac"                                     # lossless upload, stored as WAV
        st._send(audio, 1_766_400_050.0)
        assert calls["/api/v1/recordings/upload"].status_code < 300, calls["/api/v1/recordings/upload"].text
        db.expire_all()
        fl = db.query(Recording).filter(Recording.device_id == dev.id).order_by(Recording.trigger_timestamp.desc()).first()
        assert fl.id != rec.id and abs(fl.duration_seconds - 6.0) < 0.05     # stored per storage settings
        y, sr = sf.read(fl.wav_path, dtype="int16")
        assert sr == RATE and np.array_equal(y, (audio * 32767).astype("<i2"))   # bit-exact
        st.upload_format = "wav"

        class Voice:
            def speech_seconds(self, samples, rate):
                return 2.0
        st.voice = Voice()
        st._send(audio, 1_766_400_100.0)
        db.expire_all()
        talk = db.query(Recording).filter(Recording.device_id == dev.id).order_by(Recording.trigger_timestamp.desc()).first()
        assert talk.id != rec.id and np.abs(sf.read(talk.wav_path)[0]).max() == 0     # speech: audio silenced
        assert "people were talking" in (talk.notes or "")
    finally:
        db.expire_all()
        for rec in db.query(Recording).filter(Recording.device_id.in_([d.id for d in db.query(Device).filter(Device.api_key_id == "kb1")])):
            db.delete(rec)
        db.query(Device).filter(Device.api_key_id == "kb1").delete()
        s = db.query(AppSettings).filter(AppSettings.id == 1).first()
        s.device_api_keys = [k for k in (s.device_api_keys or []) if k.get("id") != "kb1"]
        s.server_reanalyze_on_upload = True
        db.commit(); db.close()
        sys.path.remove(str(BRIDGE))
