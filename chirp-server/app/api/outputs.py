"""MQTT test, detection log, OBS overlay and Prometheus metrics.

Admin (JWT), under /api/v1/settings:
  POST   /outputs/mqtt-test          send a test message (and HA discovery)
  GET    /outputs/detection-log      last lines of the detection log
  POST   /outputs/overlay-token      make or replace the overlay link
  DELETE /outputs/overlay-token      turn the overlay link off
  POST   /outputs/metrics-token      make or replace the metrics link
  DELETE /outputs/metrics-token      turn the metrics link off

Public, by token (the token carries its site on a multi-site server):
  GET /overlay/<token>               OBS browser source page
  GET /api/v1/overlay/<token>/latest latest detections for that page
  GET /metrics/<token>               Prometheus text format
"""
import os
import secrets
import time
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..services import detection_outputs as outs
from ..services.site_links import new_token, open_site_db
from .auth import require_admin

router = APIRouter(dependencies=[Depends(require_admin)])
public_router = APIRouter()
HERE = os.path.dirname(os.path.abspath(__file__))


def _s(db):
    from ..models import AppSettings
    s = db.query(AppSettings).first()
    if not s:
        raise HTTPException(500, "No settings")
    return s


def _base(s) -> str:
    return (getattr(s, "server_url", None) or "").rstrip("/")


# ── admin ──────────────────────────────────────────────────────────────
@router.post("/outputs/mqtt-test")
def mqtt_test(db: Session = Depends(get_db)):
    s = _s(db)
    if not getattr(s, "mqtt_host", None):
        raise HTTPException(400, "Enter the broker address and save first.")
    slug = outs.site_slug()
    sample = {"common_name": "Test bird", "scientific_name": None, "confidence": 1.0,
              "time": datetime.utcnow().isoformat() + "+00:00", "recording_id": None, "station": "Chirp test", "url": None,
              "test": True}
    topic = f"{(s.mqtt_topic or 'chirp').strip('/')}/{slug}"
    msgs = (outs.discovery_messages(s, slug, topic) if s.mqtt_ha_discovery is not False else []) + \
        [(f"{topic}/detection", __import__("json").dumps(sample), False)]
    try:
        outs.mqtt_send(s, msgs)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"Couldn't reach the broker: {str(e)[:200]}")
    outs._discovery_sent.add(slug)
    return {"ok": True, "topic": f"{topic}/detection", "discovery": s.mqtt_ha_discovery is not False}


@router.get("/outputs/detection-log")
def detection_log(lines: int = 200, db: Session = Depends(get_db)):
    p = outs.log_path()
    if not os.path.exists(p):
        return {"path": p, "lines": []}
    with open(p, encoding="utf-8", errors="replace") as f:
        tail = f.readlines()[-max(1, min(lines, 2000)):]
    return {"path": p, "lines": [l.rstrip("\n") for l in tail]}


def _set_token(db, field: str) -> str:
    s = _s(db)
    tok = new_token(18)
    setattr(s, field, tok)
    db.commit()
    return tok


@router.post("/outputs/overlay-token")
def make_overlay(db: Session = Depends(get_db)):
    tok = _set_token(db, "overlay_token")
    return {"token": tok, "url": f"{_base(_s(db))}/overlay/{tok}"}


@router.delete("/outputs/overlay-token", status_code=204)
def drop_overlay(db: Session = Depends(get_db)):
    _s(db).overlay_token = None
    db.commit()


@router.post("/outputs/metrics-token")
def make_metrics(db: Session = Depends(get_db)):
    tok = _set_token(db, "metrics_token")
    return {"token": tok, "url": f"{_base(_s(db))}/metrics/{tok}"}


@router.delete("/outputs/metrics-token", status_code=204)
def drop_metrics(db: Session = Depends(get_db)):
    _s(db).metrics_token = None
    db.commit()


# ── public, by token ───────────────────────────────────────────────────
def _site_for(token: str, field: str):
    """Context manager-ish: (db, settings) for the token's site, or 404."""
    cm = open_site_db(token)
    db = cm.__enter__()
    s = None
    if db is not None:
        from ..models import AppSettings
        s = db.query(AppSettings).first()
    if not s or not getattr(s, field, None) or not secrets.compare_digest(getattr(s, field), token):
        cm.__exit__(None, None, None)
        raise HTTPException(404, "Not found")
    return cm, db, s


@public_router.get("/overlay/{token}", response_class=HTMLResponse)
def overlay_page(token: str):
    cm, db, s = _site_for(token, "overlay_token")
    cm.__exit__(None, None, None)
    with open(os.path.join(HERE, "overlay.html"), encoding="utf-8") as f:
        html = f.read()
    return HTMLResponse(html, headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex",
                                       "Content-Security-Policy": "default-src 'self'; img-src * data:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'"})


@public_router.get("/api/v1/overlay/{token}/latest")
def overlay_latest(token: str, n: int = 3):
    from ..models import BirdProfile, Detection, Recording
    cm, db, s = _site_for(token, "overlay_token")
    try:
        floor = float(getattr(s, "min_confidence_display", None) or 0.15)
        since = datetime.utcnow() - timedelta(hours=24)
        rows = (db.query(Detection, Recording)
                .join(Recording, Recording.id == Detection.recording_id)
                .filter(Recording.created_at >= since, Detection.confidence >= floor, Recording.is_bat.is_(False))
                .order_by(Recording.created_at.desc(), Detection.confidence.desc()).limit(60).all())
        seen, out = set(), []
        for d, r in rows:
            if d.common_name in seen:
                continue
            seen.add(d.common_name)
            out.append({"common_name": d.common_name, "scientific_name": d.scientific_name,
                        "confidence": round(float(d.confidence), 2),
                        "time": (r.trigger_timestamp or r.created_at).isoformat() + "Z"})
            if len(out) >= max(1, min(n, 6)):
                break
        if out:
            profiles = {p.common_name: p for p in db.query(BirdProfile).filter(BirdProfile.common_name.in_([o["common_name"] for o in out]))}
            for o in out:
                p = profiles.get(o["common_name"])
                o["photo"] = p.photo_url if p and (p.photo_url or "").startswith("https://") else None
        return {"site": (getattr(s, "location_name", None) or "").split(",")[0], "detections": out}
    finally:
        cm.__exit__(None, None, None)


_metrics_cache: dict = {}


@public_router.get("/metrics/{token}", response_class=PlainTextResponse)
def metrics(token: str):
    cm, db, s = _site_for(token, "metrics_token")
    try:
        hit = _metrics_cache.get(token)
        if hit and time.time() - hit[0] < 15:
            return PlainTextResponse(hit[1], media_type="text/plain; version=0.0.4")
        text = render_metrics(db, s)
        _metrics_cache[token] = (time.time(), text)
        return PlainTextResponse(text, media_type="text/plain; version=0.0.4")
    finally:
        cm.__exit__(None, None, None)


def _esc(v) -> str:
    return str(v).replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


def render_metrics(db, s) -> str:
    from ..models import Detection, Device, Recording
    now = datetime.utcnow()
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    lines = []

    def g(name, help_, typ, samples):
        lines.append(f"# HELP {name} {help_}")
        lines.append(f"# TYPE {name} {typ}")
        for labels, v in samples:
            lab = ",".join(f'{k}="{_esc(x)}"' for k, x in labels.items())
            lines.append(f"{name}{{{lab}}} {v}" if lab else f"{name} {v}")

    try:
        from pathlib import Path
        ver = (Path(__file__).resolve().parents[2] / "VERSION").read_text().strip()
    except OSError:
        ver = "unknown"
    g("chirp_info", "Chirp server version.", "gauge", [({"version": ver}, 1)])
    g("chirp_recordings_total", "Recordings stored.", "counter", [({}, db.query(func.count(Recording.id)).filter(Recording.deleted_at.is_(None), Recording.is_live_detect_clip.isnot(True)).scalar() or 0)])
    g("chirp_detections_total", "Detections stored.", "counter", [({}, db.query(func.count(Detection.id)).scalar() or 0)])
    today = db.query(Detection).join(Recording, Recording.id == Detection.recording_id).filter(Recording.created_at >= day)
    g("chirp_detections_today", "Detections since midnight UTC.", "gauge", [({}, today.count())])
    g("chirp_species_today", "Species since midnight UTC.", "gauge",
      [({}, today.with_entities(func.count(func.distinct(Detection.common_name))).scalar() or 0)])
    hour = db.query(func.count(Detection.id)).join(Recording, Recording.id == Detection.recording_id) \
        .filter(Recording.created_at >= now - timedelta(hours=1)).scalar() or 0
    g("chirp_detections_last_hour", "Detections in the last hour.", "gauge", [({}, hour)])
    top = (db.query(Detection.common_name, func.count(Detection.id))
           .join(Recording, Recording.id == Detection.recording_id)
           .filter(Recording.created_at >= now - timedelta(days=30))
           .group_by(Detection.common_name).order_by(func.count(Detection.id).desc()).limit(200).all())
    g("chirp_species_detections_30d", "Detections per species, last 30 days (top 200).", "gauge",
      [({"species": n}, c) for n, c in top])
    devs = db.query(Device).all()
    g("chirp_station_online", "1 if the station checked in recently.", "gauge",
      [({"station": d.name, "kind": d.birdnet_backend or ""}, 1 if d.status == "online" else 0) for d in devs])
    g("chirp_station_last_seen_seconds", "Seconds since the station's last check-in.", "gauge",
      [({"station": d.name}, int((now - d.last_seen).total_seconds())) for d in devs if d.last_seen])
    try:
        from ..models import NightChunk
        pend = db.query(func.count(NightChunk.id)).filter(NightChunk.status.in_(("pending", "processing"))).scalar() or 0
        g("chirp_night_chunks_pending", "Night audio chunks waiting for analysis.", "gauge", [({}, pend)])
    except Exception:  # noqa: BLE001
        pass
    try:
        import psutil
        p = psutil.Process()
        g("chirp_process_resident_memory_bytes", "Server memory.", "gauge", [({}, p.memory_info().rss)])
        g("chirp_process_cpu_seconds_total", "Server CPU time.", "counter", [({}, round(sum(p.cpu_times()[:2]), 2))])
    except Exception:  # noqa: BLE001
        pass
    return "\n".join(lines) + "\n"
