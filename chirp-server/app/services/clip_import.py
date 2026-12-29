"""
Clips from other bird systems
=============================
What BirdWeather and BirdNET-Go imports share: a virtual device to file
recordings under, and turning a downloaded clip into a 48 kHz mono WAV that
goes through Chirp's own analysis like an upload.
"""
import json
import logging
import os
import subprocess
import uuid
from datetime import datetime, timezone
from typing import Optional

logger = logging.getLogger("chirp.clip_import")


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def parse_time(ts: str) -> Optional[datetime]:
    """ISO time with an offset ("2026-10-28T07:12:03.000-04:00"); naive UTC out."""
    if not ts:
        return None
    try:
        t = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None
    if t.tzinfo is None:
        return t
    return t.astimezone(timezone.utc).replace(tzinfo=None)


def ensure_device(db, hostname: str, name: str, platform: str, backend: str):
    from ..models import Device
    device = db.query(Device).filter(Device.hostname == hostname).first()
    if device is None:
        device = Device(name=name, api_key_id=None, hostname=hostname, platform=platform,
                        birdnet_backend=backend, status="online", last_seen=utcnow())
        db.add(device)
        db.flush()
        logger.info("%s: created virtual device %s (id=%s)", platform, name, device.id)
    else:
        device.last_seen = utcnow()
        device.status = "online"
    return device


def _duration(wav: str, fallback: float) -> float:
    try:
        probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", wav],
                               capture_output=True, timeout=30)
        return float(json.loads(probe.stdout)["format"]["duration"])
    except Exception:  # noqa: BLE001
        return fallback


def import_clip(audio: bytes, when: datetime, device_id: str, duration: float = 0.0, **fields) -> str:
    """Saves one clip as a recording and analyses it. `fields` are extra
    Recording columns (the dedup key, notes). Returns the recording id."""
    from ..config import settings
    from ..database import SessionLocal
    from ..models import Recording

    rec_id = str(uuid.uuid4())
    os.makedirs(settings.recordings_dir, exist_ok=True)
    raw = os.path.join(settings.recordings_dir, f"{rec_id}.import")
    wav = os.path.join(settings.recordings_dir, f"{rec_id}.wav")
    try:
        with open(raw, "wb") as f:
            f.write(audio)
        res = subprocess.run(["ffmpeg", "-y", "-i", raw, "-vn", "-ar", "48000", "-ac", "1",
                              "-sample_fmt", "s16", "-f", "wav", wav], capture_output=True, timeout=120)
        if res.returncode != 0:
            if os.path.exists(wav):
                os.remove(wav)
            raise RuntimeError("audio conversion failed: " + res.stderr.decode(errors="replace")[-200:])
    finally:
        try:
            os.remove(raw)
        except OSError:
            pass

    with SessionLocal() as db:
        db.add(Recording(id=rec_id, filename=os.path.basename(wav), wav_path=wav, trigger_timestamp=when,
                         duration_seconds=_duration(wav, duration), sample_rate=48000, channels=1,
                         device_id=device_id, device_count=1, pre_roll_seconds=0.0,
                         processing_status="pending", **fields))
        db.commit()

    from ..api.recordings import _process_manual_upload
    try:
        _process_manual_upload(rec_id)
    except Exception as e:  # noqa: BLE001
        logger.warning("Analysis failed for imported clip %s: %s", rec_id, e)
    return rec_id


def for_each_site(run, label: str) -> None:
    """Runs `run` once per site (or once on a one-site server); one failing site doesn't stop the rest."""
    try:
        from ..instance_registry import iter_instance_sessions
    except ImportError:          # chirp-server: one site
        run()
        return
    for instance, db in iter_instance_sessions():
        db.close()
        try:
            run()
        except Exception as e:  # noqa: BLE001
            logger.warning("%s error for instance %s (%s): %s", label, instance.id, instance.name, e)
