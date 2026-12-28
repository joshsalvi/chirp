"""BirdNET-Go-style outputs: MQTT + Home Assistant discovery, detection log,
OBS overlay and Prometheus metrics."""
import asyncio
import json
import socket
import threading
import time
import uuid
from datetime import datetime

import pytest


def _free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


@pytest.fixture
def heard():
    """A finished recording with two species (one under the display floor)."""
    from app.database import SessionLocal
    from app.models import BirdProfile, Detection, Recording
    db = SessionLocal()
    rid = str(uuid.uuid4())
    tag = uuid.uuid4().hex[:6]
    db.add(Recording(id=rid, filename=f"o{tag}.wav", wav_path=f"/tmp/o{tag}.wav", duration_seconds=3.0,
                     trigger_timestamp=datetime.utcnow(), processing_status="done"))
    db.add(Detection(recording_id=rid, common_name=f"Zo Wren {tag}", scientific_name="Zo wrenus", label="x", confidence=0.91))
    db.add(Detection(recording_id=rid, common_name=f"Zo Faint {tag}", scientific_name="Zo faintus", label="x", confidence=0.02))
    db.add(BirdProfile(label=f"Zo Wren {tag}", common_name=f"Zo Wren {tag}", scientific_name="Zo wrenus", photo_url="https://example.org/wren.jpg"))
    db.commit()
    yield db, rid, f"Zo Wren {tag}"
    db.query(Detection).filter(Detection.recording_id == rid).delete()
    db.query(Recording).filter(Recording.id == rid).delete()
    db.query(BirdProfile).filter(BirdProfile.common_name == f"Zo Wren {tag}").delete()
    db.commit(); db.close()


def _settings(**kw):
    from app.database import SessionLocal
    from app.models import AppSettings
    db = SessionLocal(); s = db.query(AppSettings).first()
    old = {k: getattr(s, k) for k in kw}
    for k, v in kw.items():
        setattr(s, k, v)
    db.commit(); db.close()
    return old


def test_overlay_page_and_feed(client, heard):
    db, rid, name = heard
    t = client.post("/api/v1/settings/outputs/overlay-token").json()
    tok = t["token"]
    assert t["url"].endswith(f"/overlay/{tok}")
    page = client.get(f"/overlay/{tok}")
    assert page.status_code == 200 and "Chirp overlay" in page.text and page.headers["x-robots-tag"] == "noindex"
    latest = client.get(f"/api/v1/overlay/{tok}/latest").json()
    names = [d["common_name"] for d in latest["detections"]]
    assert name in names and not any(n.startswith("Zo Faint") for n in names)       # display floor applies
    d = next(x for x in latest["detections"] if x["common_name"] == name)
    assert d["photo"] == "https://example.org/wren.jpg" and d["confidence"] == 0.91
    assert client.get("/overlay/nope").status_code == 404
    assert client.get(f"/api/v1/overlay/{tok}x/latest").status_code == 404
    new = client.post("/api/v1/settings/outputs/overlay-token").json()["token"]
    assert client.get(f"/overlay/{tok}").status_code == 404 and client.get(f"/overlay/{new}").status_code == 200  # replaced
    assert client.delete("/api/v1/settings/outputs/overlay-token").status_code == 204
    assert client.get(f"/overlay/{new}").status_code == 404


def test_prometheus_metrics(client, heard):
    tok = client.post("/api/v1/settings/outputs/metrics-token").json()["token"]
    r = client.get(f"/metrics/{tok}")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/plain")
    body = r.text
    for m in ("chirp_info{version=", "chirp_recordings_total ", "chirp_detections_today ", "chirp_species_detections_30d{species=\"Zo Wren"):
        assert m in body, m
    assert "# TYPE chirp_detections_total counter" in body
    assert client.get("/metrics/wrong").status_code == 404
    client.delete("/api/v1/settings/outputs/metrics-token")


def test_detection_log(client, heard, tmp_path, monkeypatch):
    from app.services import detection_outputs as outs
    db, rid, name = heard
    monkeypatch.setattr(outs, "log_path", lambda: str(tmp_path / "detections.log"))
    old = _settings(detection_log_enabled=True, mqtt_enabled=False)
    try:
        outs.publish(db, rid)
        lines = (tmp_path / "detections.log").read_text().splitlines()
        assert len(lines) == 1 and f"\t{name}\tZo wrenus\t0.91\t" in lines[0]
        assert client.get("/api/v1/settings/outputs/detection-log").json()["lines"] == lines
    finally:
        _settings(**old)


def test_shared_server_refuses_private_brokers(monkeypatch):
    from app.services import detection_outputs as outs
    monkeypatch.setattr(outs, "shared_server", lambda: True)
    assert "private" in outs.check_target("127.0.0.1") and "private" in outs.check_target("192.168.1.10")
    assert outs.check_target("bad host!") is not None
    monkeypatch.setattr(outs, "shared_server", lambda: False)
    assert outs.check_target("192.168.1.10") is None                                   # a home server may


@pytest.fixture
def broker():
    amqtt = pytest.importorskip("amqtt.broker")
    port = _free_port()
    loop = asyncio.new_event_loop()
    threading.Thread(target=loop.run_forever, daemon=True).start()
    # Made inside its own loop: other tests may have closed the default one.
    async def make():
        b = amqtt.Broker({"listeners": {"default": {"type": "tcp", "bind": f"127.0.0.1:{port}"}},
                          "plugins": {"amqtt.plugins.authentication.AnonymousAuthPlugin": {"allow_anonymous": True}}})
        await b.start()
        return b
    b = asyncio.run_coroutine_threadsafe(make(), loop).result(10)
    yield port
    asyncio.run_coroutine_threadsafe(b.shutdown(), loop).result(10)
    loop.call_soon_threadsafe(loop.stop)


def test_mqtt_and_home_assistant_discovery(client, heard, broker, monkeypatch):
    # The test broker is on 127.0.0.1; other tests can leave the server looking shared.
    monkeypatch.setenv("CHIRP_ALLOW_PRIVATE_TARGETS", "1")
    import paho.mqtt.client as mqtt
    from app.services import detection_outputs as outs
    db, rid, name = heard
    got = []
    sub = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    sub.on_message = lambda c, u, m: got.append((m.topic, m.payload.decode(), m.retain))
    sub.connect("127.0.0.1", broker); sub.subscribe("#"); sub.loop_start()
    time.sleep(0.5)
    old = _settings(mqtt_enabled=True, mqtt_host="127.0.0.1", mqtt_port=broker, mqtt_topic="birds",
                    mqtt_ha_discovery=True, mqtt_username=None, detection_log_enabled=False)
    outs._discovery_sent.clear()
    try:
        r = client.post("/api/v1/settings/outputs/mqtt-test")
        assert r.status_code == 200, r.text
        slug = outs.site_slug()
        outs.publish(db, rid)
        for _ in range(50):
            if any(t.endswith("/today") for t, _, _ in got):
                break
            time.sleep(0.1)
        topics = {t for t, _, _ in got}
        assert f"homeassistant/sensor/chirp_{slug}/last_bird/config" in topics
        cfg = json.loads(next(p for t, p, _ in got if t.endswith("last_bird/config")))
        assert cfg["state_topic"] == f"birds/{slug}/last" and cfg["device"]["manufacturer"] == "Chirp"
        dets = [json.loads(p) for t, p, _ in got if t == f"birds/{slug}/detection"]
        assert any(d.get("test") for d in dets), sorted(topics)                         # the test message
        real = [d for d in dets if d["common_name"] == name]
        assert real and real[0]["confidence"] == 0.91 and real[0]["recording_id"] == rid
        assert not any(d["common_name"].startswith("Zo Faint") for d in dets)
        today = json.loads(next(p for t, p, _ in got if t == f"birds/{slug}/today"))
        assert today["detections"] >= 2 and today["species"] >= 1
    finally:
        sub.loop_stop(); sub.disconnect()
        _settings(**old)
