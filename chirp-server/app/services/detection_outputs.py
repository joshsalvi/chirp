"""Detections out of Chirp, for other tools (BirdNET-Go users will know these):

  MQTT          one message per detection, retained "last" and "today" topics,
                Home Assistant discovery so a Chirp device with sensors appears
  Detection log one line per detection in data/logs/, for OBS text sources,
                tail -f, or anything that reads a file

Called once per finished recording (api/recordings.py, after watched-bird
alerts). Never raises: an unreachable broker must not stop processing.
"""
from __future__ import annotations

import ipaddress
import json
import logging
import os
import re
import socket
import threading
from datetime import datetime, timezone
from typing import Optional

logger = logging.getLogger("chirp.outputs")
LOG_MAX_BYTES = 5 * 1024 * 1024
_discovery_sent: set = set()
_lock = threading.Lock()


# ── where am I ─────────────────────────────────────────────────────────
def site_slug() -> str:
    """'chirp' on a one-site server; the site's 8-character id on a multi-site one."""
    try:
        from .site_links import current_site_prefix
        return current_site_prefix() or "chirp"
    except Exception:  # noqa: BLE001
        return "chirp"


def shared_server() -> bool:
    """True when other people's sites run on this server (ourchirp.com): then
    outbound connections a site configures must not reach private networks."""
    if os.environ.get("CHIRP_ALLOW_PRIVATE_TARGETS") == "1":
        return False
    try:
        from ..registry_db import RegistrySessionLocal
        from ..registry_models import Instance
        with RegistrySessionLocal() as r:
            return r.query(Instance).count() > 1
    except Exception:  # noqa: BLE001  one-site server: no registry
        return False


def check_target(host: str, what: str = "broker") -> Optional[str]:
    """None if this server may connect to host, else why not. `what` names it in the message."""
    host = (host or "").strip()
    if not host or len(host) > 253 or not re.match(r"^[A-Za-z0-9.\-:\[\]]+$", host):
        return f"Enter the {what}'s host name or IP address." if what == "broker" else f"Enter the {what}."
    if not shared_server():
        return None
    try:
        addrs = {ai[4][0] for ai in socket.getaddrinfo(host.strip("[]"), None)}
    except OSError:
        return f"Can't find {host}."
    for a in addrs:
        ip = ipaddress.ip_address(a.split("%")[0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified:
            return ("This server is shared, so it can't reach private network addresses. "
                    f"Use a {what} reachable on the internet, or run your own Chirp server at home.")
    return None


# ── what was heard ─────────────────────────────────────────────────────
def events_for(db, rec_id: str) -> list:
    from ..models import AppSettings, Detection, Device, Recording
    rec = db.query(Recording).filter(Recording.id == rec_id).first()
    if not rec or getattr(rec, "is_bat", False):
        return []
    s = db.query(AppSettings).first()
    floor = float(getattr(s, "min_confidence_display", None) or 0.0)
    dev = db.query(Device).filter(Device.id == rec.device_id).first() if rec.device_id else None
    best = {}
    for d in db.query(Detection).filter(Detection.recording_id == rec_id).all():
        c = float(d.confidence or 0)
        if c < floor or not d.common_name:
            continue
        if d.common_name not in best or c > best[d.common_name]["confidence"]:
            best[d.common_name] = {"common_name": d.common_name, "scientific_name": d.scientific_name,
                               "confidence": round(c, 3)}
    when = rec.trigger_timestamp or rec.created_at
    iso = when.replace(tzinfo=timezone.utc).isoformat() if isinstance(when, datetime) else None
    base = (getattr(s, "server_url", None) or "").rstrip("/")
    return [{**b, "time": iso, "recording_id": rec.id, "station": dev.name if dev else None,
             "url": f"{base}/recordings/{rec.id}" if base else None}
            for b in sorted(best.values(), key=lambda x: -x["confidence"])]


def today_counts(db) -> dict:
    from sqlalchemy import func
    from ..models import Detection, Recording
    start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    q = db.query(Detection).join(Recording, Recording.id == Detection.recording_id).filter(Recording.created_at >= start)
    return {"detections": q.count(),
            "species": q.with_entities(func.count(func.distinct(Detection.common_name))).scalar() or 0}


# ── detection log ──────────────────────────────────────────────────────
def log_path() -> str:
    from ..config import settings
    d = os.path.join(settings.data_dir, "logs")
    os.makedirs(d, exist_ok=True)
    slug = site_slug()
    return os.path.join(d, "detections.log" if slug == "chirp" else f"detections-{slug}.log")


def write_log(events: list) -> None:
    if not events:
        return
    p = log_path()
    with _lock:
        if os.path.exists(p) and os.path.getsize(p) > LOG_MAX_BYTES:
            os.replace(p, p + ".1")
        with open(p, "a", encoding="utf-8") as f:
            for e in events:
                f.write(f"{e['time'] or ''}\t{e['common_name']}\t{e['scientific_name'] or ''}\t"
                        f"{e['confidence']:.2f}\t{e['station'] or ''}\n")


# ── MQTT ───────────────────────────────────────────────────────────────
def _device(s, slug: str) -> dict:
    try:
        from pathlib import Path
        ver = (Path(__file__).resolve().parents[2] / "VERSION").read_text().strip()
    except OSError:
        ver = None
    name = getattr(s, "location_name", None) or "Chirp"
    return {"identifiers": [f"chirp_{slug}"], "name": f"Chirp {name.split(',')[0]}"[:60],
            "manufacturer": "Chirp", "model": "Chirp bird monitoring", "sw_version": ver,
            **({"configuration_url": s.server_url} if getattr(s, "server_url", None) else {})}


def discovery_messages(s, slug: str, topic: str) -> list:
    dev = _device(s, slug)
    sensors = [
        ("last_bird", "Last bird", f"{topic}/last", "{{ value_json.common_name }}", {"icon": "mdi:bird", "json_attributes_topic": f"{topic}/last"}),
        ("last_confidence", "Last bird confidence", f"{topic}/last", "{{ (value_json.confidence * 100) | round(0) }}",
         {"unit_of_measurement": "%", "icon": "mdi:percent"}),
        ("species_today", "Species today", f"{topic}/today", "{{ value_json.species }}", {"state_class": "measurement", "icon": "mdi:feather"}),
        ("detections_today", "Detections today", f"{topic}/today", "{{ value_json.detections }}", {"state_class": "measurement", "icon": "mdi:counter"}),
    ]
    out = []
    for key, name, st, tmpl, extra in sensors:
        cfg = {"name": name, "unique_id": f"chirp_{slug}_{key}", "object_id": f"chirp_{slug}_{key}",
               "state_topic": st, "value_template": tmpl, "device": dev, **extra}
        out.append((f"homeassistant/sensor/chirp_{slug}/{key}/config", json.dumps(cfg), True))
    return out


def mqtt_messages(s, events: list, today: dict, slug: str, first: bool) -> list:
    topic = f"{(getattr(s, 'mqtt_topic', None) or 'chirp').strip('/')}/{slug}"
    msgs = []
    if first and getattr(s, "mqtt_ha_discovery", True) is not False:
        msgs += discovery_messages(s, slug, topic)
    for e in events:
        msgs.append((f"{topic}/detection", json.dumps(e), False))
    if events:
        msgs.append((f"{topic}/last", json.dumps(events[0]), True))
    msgs.append((f"{topic}/today", json.dumps(today), True))
    return msgs


def mqtt_send(s, msgs: list, timeout: float = 10.0) -> None:
    import paho.mqtt.publish as publish
    host = (s.mqtt_host or "").strip()
    why = check_target(host)
    if why:
        raise ValueError(why)
    auth = {"username": s.mqtt_username, "password": s.mqtt_password or ""} if s.mqtt_username else None
    tls = {} if getattr(s, "mqtt_tls", False) else None
    publish.multiple([{"topic": t, "payload": p, "qos": 1, "retain": r} for t, p, r in msgs],   # QoS 1: the broker confirms each
                     hostname=host, port=int(s.mqtt_port or (8883 if tls is not None else 1883)),
                     client_id="", auth=auth, tls=tls, keepalive=int(timeout))


def _snapshot(s) -> object:
    class S:  # plain copy: the session closes before the thread runs
        pass
    c = S()
    for k in ("mqtt_host", "mqtt_port", "mqtt_username", "mqtt_password", "mqtt_tls", "mqtt_topic",
              "mqtt_ha_discovery", "location_name", "server_url"):
        setattr(c, k, getattr(s, k, None))
    return c


def publish(db, rec_id: str) -> None:
    try:
        from ..models import AppSettings
        s = db.query(AppSettings).first()
        if not s or not (getattr(s, "mqtt_enabled", False) or getattr(s, "detection_log_enabled", False)):
            return
        events = events_for(db, rec_id)
        if getattr(s, "detection_log_enabled", False):
            write_log(events)
        if getattr(s, "mqtt_enabled", False) and getattr(s, "mqtt_host", None) and events:
            slug = site_slug()
            first = slug not in _discovery_sent
            msgs = mqtt_messages(s, events, today_counts(db), slug, first)
            snap = _snapshot(s)

            def run():
                try:
                    mqtt_send(snap, msgs)
                    _discovery_sent.add(slug)
                except Exception as e:  # noqa: BLE001
                    logger.warning("MQTT: %s", e)
            threading.Thread(target=run, daemon=True, name="mqtt").start()
    except Exception as e:  # noqa: BLE001
        logger.warning("Detection outputs for %s: %s", rec_id, e)
