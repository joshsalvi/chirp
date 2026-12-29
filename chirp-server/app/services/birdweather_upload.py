"""
Sharing to BirdWeather
======================
Sends this site's detections to its own BirdWeather station every 5 minutes,
for BirdWeather's public map. Off until an admin turns it on; sending the
sound as well is a second switch.

API (https://app.birdweather.com/api/v1, station token in the path):
  POST /stations/{token}/soundscapes?timestamp=   body: the audio -> {"soundscape": {"id"}}
  POST /stations/{token}/detections               JSON -> 201, or 422 for a bird it doesn't know

Only recordings from this site's own stations go: not phone walks (another
place), nor clips imported from BirdWeather, BirdNET-Go, Haikubox or Bird
Buddy (they can report for themselves). Recording.birdweather_sent_at marks
what's done, and birdweather_sent keeps a half-sent one from being sent twice.
"""
import logging
import os
import re
import subprocess
import threading
from datetime import datetime, timedelta, timezone
from typing import Optional

import httpx

from .clip_import import for_each_site, utcnow

logger = logging.getLogger("chirp.birdweather_upload")

API_BASE = "https://app.birdweather.com/api/v1"
POLL_INTERVAL_SECONDS = 5 * 60
SETTLE = timedelta(minutes=2)          # after processing: time to re-check or clear a recording
MAX_AGE = timedelta(hours=24)          # after an outage, no older than this
MAX_RECORDINGS = 100                   # a pass
DEFAULT_MIN_CONF = 0.7
NOT_BIRDS = re.compile(r"\b(human|dog|engine|siren|gun|fireworks?|power tools|noise|environmental)\b", re.I)


class Refused(Exception):
    """BirdWeather turned the token down."""


class TryLater(Exception):
    """Busy, down or unreachable."""


def _iso(t: datetime) -> str:
    return t.replace(tzinfo=timezone.utc).isoformat(timespec="milliseconds")


def birds(rec, floor: float) -> list:
    """The best detection of each bird in a recording, at or above `floor`."""
    best = {}
    for d in rec.detections:
        c = float(d.confidence or 0)
        if c < floor or not d.common_name or not d.scientific_name or NOT_BIRDS.search(d.common_name):
            continue
        if d.common_name not in best or c > float(best[d.common_name].confidence):
            best[d.common_name] = d
    return sorted(best.values(), key=lambda d: d.start_time or 0)


def has_people(rec) -> bool:
    """People were recognized, or the camera bridge already removed the sound for that reason."""
    return "Audio removed" in (rec.notes or "") or any(
        "human" in f"{d.common_name} {d.label}".lower() for d in rec.detections)


def _flac(wav: str) -> Optional[bytes]:
    try:
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", wav, "-ac", "1", "-ar", "48000", "-sample_fmt", "s16",
                            "-f", "flac", "-"], capture_output=True, timeout=60)
        return r.stdout if r.returncode == 0 and r.stdout else None
    except Exception:  # noqa: BLE001
        return None


class BirdWeatherUploader:
    def __init__(self):
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="birdweather-upload")
        self._thread.start()

    def stop(self):
        self._stop.set()

    def _loop(self):
        while not self._stop.is_set():
            try:
                for_each_site(self.run, "BirdWeather upload")
            except Exception as e:  # noqa: BLE001
                logger.warning("BirdWeather upload error: %s", e)
            self._stop.wait(POLL_INTERVAL_SECONDS)

    # ── API ───────────────────────────────────────────────────────────────

    @staticmethod
    def _call(c: httpx.Client, method: str, url: str, **kw) -> httpx.Response:
        try:
            r = c.request(method, url, **kw)
        except httpx.HTTPError as e:
            raise TryLater(f"Couldn't reach BirdWeather ({e.__class__.__name__}).")
        if r.status_code in (401, 403, 404):
            raise Refused("BirdWeather didn't accept the station token.")
        if r.status_code == 429 or r.status_code >= 500:
            raise TryLater(f"BirdWeather answered {r.status_code}; Chirp will try again.")
        return r

    def check(self, token: str) -> dict:
        """For Settings → Test: reads the station's totals, sends nothing."""
        with httpx.Client(timeout=20) as c:
            r = self._call(c, "GET", f"{API_BASE}/stations/{token.strip()}/stats", params={"period": "all"})
            if r.status_code != 200:
                raise TryLater(f"BirdWeather answered {r.status_code}.")
            d = r.json() or {}
        return {"ok": True, "detections": d.get("detections"), "species": d.get("species")}

    # ── One pass ──────────────────────────────────────────────────────────

    def run(self) -> int:
        """Sends what's new for the current site. Returns how many detections."""
        from ..database import SessionLocal
        from ..models import AppSettings, Device, POLLED_BACKENDS, Recording

        with self._lock, SessionLocal() as db:
            s = db.query(AppSettings).filter(AppSettings.id == 1).first()
            token = (getattr(s, "birdweather_upload_token", None) or "").strip() if s else ""
            if not token or not getattr(s, "birdweather_upload_enabled", False):
                return 0
            now = utcnow()
            since = max(s.birdweather_upload_since or now, now - MAX_AGE)
            floor = max(float(s.birdweather_upload_min_conf or DEFAULT_MIN_CONF),
                        float(getattr(s, "min_confidence_display", None) or 0))
            stations = db.query(Device.id).filter(
                Device.api_key_id.isnot(None),
                Device.birdnet_backend.is_(None) | Device.birdnet_backend.notin_(POLLED_BACKENDS))
            if s.birdweather_upload_device_id:
                stations = stations.filter(Device.id == s.birdweather_upload_device_id)
            recs = (db.query(Recording).filter(
                        Recording.birdweather_sent_at.is_(None), Recording.deleted_at.is_(None),
                        Recording.processing_status == "done", Recording.is_bat.isnot(True),
                        Recording.is_live_session.isnot(True), Recording.is_live_detect_clip.isnot(True),
                        Recording.trigger_timestamp >= since, Recording.created_at <= now - SETTLE,
                        Recording.device_id.in_(stations))
                    .order_by(Recording.trigger_timestamp).limit(MAX_RECORDINGS).all())
            sent, error = 0, None
            try:
                with httpx.Client(timeout=60, headers={"User-Agent": "Chirp (ourchirp.com)"}) as c:
                    for rec in recs:
                        sent += self._send(c, db, token, rec, floor, bool(s.birdweather_upload_audio))
            except (Refused, TryLater) as e:
                error = str(e)
            s.birdweather_upload_last_at = now
            s.birdweather_upload_last_error = error
            db.commit()
            if sent:
                logger.info("BirdWeather: sent %d detection(s)", sent)
            return sent

    def _send(self, c: httpx.Client, db, token: str, rec, floor: float, with_audio: bool) -> int:
        """One recording. What went is saved as it goes, so a retry carries on from there."""
        state = dict(rec.birdweather_sent or {})
        done = list(state.get("birds") or [])

        def save(finished: bool = False):
            rec.birdweather_sent = {**state, "birds": list(done)}
            if finished:
                rec.birdweather_sent_at = utcnow()
            db.commit()

        todo = birds(rec, floor)
        base = f"{API_BASE}/stations/{token}"
        # trigger_timestamp is the moment the station triggered; the file starts before it.
        start = rec.trigger_timestamp - timedelta(seconds=float(rec.pre_roll_seconds or 0))
        if todo and with_audio and "soundscape" not in state and not has_people(rec) \
                and rec.wav_path and os.path.exists(rec.wav_path):
            audio = _flac(rec.wav_path)
            if audio:
                r = self._call(c, "POST", f"{base}/soundscapes", params={"timestamp": _iso(start)},
                               content=audio, headers={"Content-Type": "audio/flac"})
                # Not taken: the detections still go, without sound.
                state["soundscape"] = ((r.json() or {}).get("soundscape") or {}).get("id") if r.status_code in (200, 201) else None
                save()
        sent = 0
        for d in todo:
            if d.common_name in done:
                continue
            a, b = float(d.start_time or 0), float(d.end_time or 0)
            body = {"timestamp": _iso(start + timedelta(seconds=a)), "commonName": d.common_name,
                    "scientificName": d.scientific_name, "confidence": round(float(d.confidence), 4)}
            if state.get("soundscape"):
                body |= {"soundscapeId": state["soundscape"], "soundscapeStartTime": a, "soundscapeEndTime": b}
            r = self._call(c, "POST", f"{base}/detections", json=body)
            if r.status_code in (200, 201):
                sent += 1
            else:
                logger.info("BirdWeather didn't take %s (%s)", d.common_name, r.status_code)
            done.append(d.common_name)
            save()
        save(finished=True)
        return sent


_uploader: Optional[BirdWeatherUploader] = None


def get_uploader() -> BirdWeatherUploader:
    global _uploader
    if _uploader is None:
        _uploader = BirdWeatherUploader()
    return _uploader
