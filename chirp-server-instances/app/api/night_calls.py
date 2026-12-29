"""
Night flight calls (Settings → Experimental): stations upload night audio,
Nighthawk lists the calls. See services/nighthawk_service.py.

POST /upload is the station's (X-API-Key, like recordings/upload); the rest
is for the app. Experimental model status lives here too (/status).
"""
import logging
import os
import re
import threading
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import (APIRouter, BackgroundTasks, Depends, File, Form, Header, HTTPException,
                     Query, UploadFile, status)
from fastapi.responses import FileResponse, Response
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import AppSettings, Device, FlightCall, NightChunk
from ..services import nighthawk_service as nh

logger = logging.getLogger("chirp.night_calls")
router = APIRouter()
MAX_CHUNK_BYTES = 200 * 1024 * 1024


def _valid_key(db: Session, key: Optional[str]) -> bool:
    s = db.query(AppSettings).filter(AppSettings.id == 1).first()
    keys = [k.get("key") for k in ((s.device_api_keys if s else None) or []) if k.get("key")]
    if settings.device_api_key:
        keys.append(settings.device_api_key)
    return bool(key) and key in keys


@router.get("/accepting")
def night_audio_accepting(x_api_key: Optional[str] = Header(None), db: Session = Depends(get_db)):
    """Asked by stations (device 1.4.0+) every 15 minutes: whether this
    server wants night audio, and when (local time in `timezone`)."""
    if not _valid_key(db, x_api_key):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or missing X-API-Key")
    s = db.query(AppSettings).filter(AppSettings.id == 1).first()
    return {
        "enabled": bool(s and s.exp_nighthawk_enabled) and nh.available() is None,
        "start": (s.exp_nighthawk_start if s else None) or "21:00",
        "end": (s.exp_nighthawk_end if s else None) or "05:00",
        "timezone": (s.timezone if s else None) or "UTC",
        "sample_rate": 22050,
        "chunk_minutes": 10,
    }


@router.post("/upload", status_code=202)
def upload_night_audio(
    background_tasks: BackgroundTasks,
    started_at: str = Form(..., description="UTC ISO time the chunk's first sample was recorded"),
    duration_seconds: float = Form(...),
    sample_rate: int = Form(...),
    device_serial: Optional[str] = Form(None),
    file: UploadFile = File(...),
    x_api_key: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """One chunk of night audio from a station (device 1.4.0+). 410 when
    night audio is off here, so the station drops the file instead of
    retrying it."""
    if not _valid_key(db, x_api_key):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or missing X-API-Key")
    s = db.query(AppSettings).filter(AppSettings.id == 1).first()
    if not (s and s.exp_nighthawk_enabled):
        raise HTTPException(status_code=410, detail="Night flight calls are off on this server")
    why = nh.available()
    if why:
        raise HTTPException(status_code=503, detail=why)
    try:
        started = datetime.fromisoformat(started_at.replace("Z", "+00:00"))
        if started.tzinfo:
            started = started.astimezone(timezone.utc).replace(tzinfo=None)
    except ValueError:
        raise HTTPException(status_code=400, detail="started_at must be ISO 8601")
    data = file.file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty file")
    if len(data) > MAX_CHUNK_BYTES:
        raise HTTPException(status_code=413, detail="Chunk too large")
    device_id = None
    if device_serial:
        dev = db.query(Device).filter(Device.hostname == device_serial).first()
        device_id = dev.id if dev else None
    cid = str(uuid.uuid4())
    ext = os.path.splitext(file.filename or "")[1].lower() or ".flac"
    path = nh.audio_dir() / f"{cid}{ext}"
    path.write_bytes(data)
    db.add(NightChunk(id=cid, device_id=device_id, started_at=started, duration_seconds=duration_seconds,
                      sample_rate=sample_rate, path=str(path), status="pending"))
    db.commit()
    background_tasks.add_task(nh.process_chunk, cid)
    return {"chunk_id": cid, "status": "queued"}


def _call_out(c: FlightCall) -> dict:
    d = nh.describe(c.level, c.category, c.common_name, c.family, c.order, c.group)
    return {
        "id": c.id, "detected_at": c.detected_at.isoformat() + "Z", "night": c.night,
        "level": c.level, "level_label": d["level_label"], "category": c.category, "name": d["name"],
        "common_name": c.common_name, "scientific_name": c.scientific_name,
        "family": c.family, "family_name": d["family_name"], "order": c.order, "group": c.group,
        "group_members": d["members"] if c.level == "group" else None,
        "prob": round(c.prob or 0, 3), "duration": round(c.duration or 0, 2),
        "has_clip": bool(c.clip_path and os.path.exists(c.clip_path)),
    }


@router.get("/nights")
def list_nights(limit: int = Query(60, ge=1, le=366), db: Session = Depends(get_db)):
    """Nights with calls, newest first: counts by name."""
    rows = db.query(FlightCall.night, FlightCall.level, FlightCall.common_name, FlightCall.category,
                     FlightCall.family, FlightCall.order, FlightCall.group).all()
    by = {}
    for night, level, com, cat, fam, order, grp in rows:
        n = by.setdefault(night, {"night": night, "calls": 0, "names": Counter(), "levels": {},
                                  "by_level": Counter()})
        n["calls"] += 1
        n["by_level"][level] += 1
        if level == "order":          # "Songbird" alone says little; counted, not listed
            continue
        name = nh.describe(level, cat, com, fam, order, grp)["name"]
        n["names"][name] += 1
        n["levels"][name] = level
    out = []
    for night in sorted(by, reverse=True)[:limit]:
        n = by[night]
        out.append({"night": night, "calls": n["calls"], "by_level": dict(n["by_level"]),
                    "top": [{"name": k, "count": v, "level": n["levels"][k]}
                            for k, v in n["names"].most_common(8)],
                    "species": sum(1 for k in n["names"] if n["levels"][k] == "species")})
    return {"nights": out}


ALL_LEVELS = ("species", "group", "family", "order")


def _search_text(c: FlightCall, d: dict) -> str:
    """Everything a search can match for a call: its names, family, order,
    sound-alike group and that group's species."""
    parts = [d["name"], c.common_name, c.scientific_name, c.family, d["family_name"], c.order,
             nh.ORDER_NAMES.get(c.order or ""), c.group, d["level_label"], *(d["members"] or [])]
    return " ".join(p for p in parts if p).lower()


def _matches(text: str, words: list) -> bool:
    # Each word matches at the start of a word: "thr" finds thrush, not "Northern".
    return all(re.search(r"(^|[^a-z0-9])" + re.escape(w), text) for w in words)


@router.get("")
def list_calls(night: Optional[str] = None, start: Optional[str] = None, end: Optional[str] = None,
               include_unnarrowed: bool = False,
               levels: Optional[str] = Query(None, description="Comma list of species, group, family, order"),
               min_prob: float = Query(0.0, ge=0.0, le=1.0),
               q: Optional[str] = Query(None, max_length=100),
               limit: int = Query(500, ge=1, le=5000), offset: int = Query(0, ge=0),
               db: Session = Depends(get_db)):
    """Calls for a night (or nights start..end, YYYY-MM-DD, inclusive), newest
    first, filtered by how far Nighthawk got (levels), its confidence
    (min_prob) and a search of names, families and sound-alike groups (q).
    Without levels, order-level calls ("Songbird") are left out unless
    include_unnarrowed. by_level counts the calls that pass the confidence
    and search filters at each level; "unnarrowed" is its order count."""
    query = db.query(FlightCall)
    if night:
        query = query.filter(FlightCall.night == night)
    if start:
        query = query.filter(FlightCall.night >= start)
    if end:
        query = query.filter(FlightCall.night <= end)
    if min_prob > 0:
        query = query.filter(FlightCall.prob >= min_prob)
    if levels:
        want = {x.strip() for x in levels.split(",")} & set(ALL_LEVELS)
    else:
        want = set(ALL_LEVELS[:3]) | ({"order"} if include_unnarrowed else set())
    words = [w for w in (q or "").lower().split() if w]
    query = query.order_by(FlightCall.detected_at.desc())

    if words:
        by_level, kept = Counter(), []
        for c in query.all():
            d = nh.describe(c.level, c.category, c.common_name, c.family, c.order, c.group)
            if not _matches(_search_text(c, d), words):
                continue
            by_level[c.level] += 1
            if c.level in want:
                kept.append(c)
        total, rows = len(kept), kept[offset:offset + limit]
    else:
        by_level = Counter(dict(query.with_entities(FlightCall.level, func.count(FlightCall.id))
                                .group_by(FlightCall.level).order_by(None).all()))
        query = query.filter(FlightCall.level.in_(want)) if want else query.filter(False)
        total = query.count()
        rows = query.offset(offset).limit(limit).all()
    return {"calls": [_call_out(c) for c in rows], "total": total,
            "by_level": {k: by_level.get(k, 0) for k in ALL_LEVELS},
            "unnarrowed": by_level.get("order", 0)}


@router.get("/status")
def experimental_status(db: Session = Depends(get_db)):
    """Experimental models: BirdNET v3 download state, Nighthawk availability
    and the night-audio queue."""
    from ..services import birdnet3, more_species, perch
    s = db.query(AppSettings).filter(AppSettings.id == 1).first()
    chunks = db.query(NightChunk).order_by(NightChunk.created_at.desc()).limit(200).all()
    last = next((c for c in chunks if c.status == "done"), None)
    return {
        "birdnet3": birdnet3.status(),
        "perch2": perch.status(),
        "more_species": more_species.status(),
        "nighthawk": {
            "available": nh.available() is None,
            "why": nh.available(),
            "enabled": bool(s and s.exp_nighthawk_enabled),
            "pending": sum(1 for c in chunks if c.status in ("pending", "processing")),
            "errors": sum(1 for c in chunks if c.status == "error"),
            "last_processed": (last.processed_at.isoformat() + "Z") if last and last.processed_at else None,
            "calls": db.query(FlightCall).count(),
        },
    }


@router.post("/birdnet3/download")
def birdnet3_download():
    from ..services import birdnet3
    return birdnet3.ensure_downloaded()


@router.post("/perch2/download")
def perch2_download():
    from ..services import perch
    return perch.ensure_downloaded()


_render_lock = threading.Semaphore(2)    # on-demand spectrograms for older calls


def _clip_for(db: Session, call_id: str) -> str:
    """Clip path for a call; the session is closed before any file work so a
    page of thumbnails can't use up the connection pool (it did: 1,151 calls
    on the first night, and Play then timed out waiting for a connection)."""
    c = db.query(FlightCall.clip_path).filter(FlightCall.id == call_id).first()
    db.close()
    if not c or not c[0] or not os.path.exists(c[0]):
        raise HTTPException(status_code=404, detail="No clip for this call")
    return c[0]


@router.get("/{call_id}/audio")
def call_audio(call_id: str, db: Session = Depends(get_db)):
    """The clip as WAV: short, and every browser and the iPhone app play it."""
    import io
    import soundfile as sf
    path = _clip_for(db, call_id)
    y, sr = sf.read(path, dtype="int16", always_2d=False)
    buf = io.BytesIO()
    sf.write(buf, y, sr, format="WAV", subtype="PCM_16")
    return Response(buf.getvalue(), media_type="audio/wav",
                    headers={"Cache-Control": "public, max-age=2592000, immutable",
                             "Content-Disposition": f'inline; filename="flight_call_{call_id[:8]}.wav"'})


@router.get("/{call_id}")
def get_call(call_id: str, db: Session = Depends(get_db)):
    """One call, for its own page."""
    c = db.query(FlightCall).filter(FlightCall.id == call_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Not found")
    out = _call_out(c)
    dev = db.query(Device).filter(Device.id == c.device_id).first() if c.device_id else None
    out["device_name"] = dev.name if dev else None
    out["prob_species"] = round(c.prob_species, 3) if c.prob_species is not None else None
    return out


@router.get("/{call_id}/spectrogram")
def call_spectrogram(call_id: str, large: bool = False, db: Session = Depends(get_db)):
    """Spectrogram of the clip: small (made when the call was found; older
    calls get one on first request) or large, with axes, for the call page."""
    path = _clip_for(db, call_id)
    png = nh.spectrogram_path(path, large)
    if not os.path.exists(png):
        with _render_lock:
            if not os.path.exists(png):
                nh.render_spectrogram(path, png, large)
    return FileResponse(png, media_type="image/png",
                        headers={"Cache-Control": "public, max-age=2592000, immutable"})


@router.delete("/{call_id}")
def delete_call(call_id: str, db: Session = Depends(get_db)):
    c = db.query(FlightCall).filter(FlightCall.id == call_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Not found")
    for p in ((c.clip_path, nh.spectrogram_path(c.clip_path), nh.spectrogram_path(c.clip_path, True))
              if c.clip_path else ()):
        if p and os.path.exists(p):
            os.remove(p)
    db.delete(c); db.commit()
    return {"ok": True}
