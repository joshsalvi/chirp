"""
BirdNET-Go import
=================
Brings a BirdNET-Go station's clips into Chirp every 5 minutes, over
BirdNET-Go's public read API (no sign-in). Each clip is analysed by Chirp
like an upload; what BirdNET-Go heard is kept in the recording's notes.

  GET {url}/api/v2/health
  GET {url}/api/v2/detections?start_date=&end_date=&numResults=&offset=
      Newest first. Both dates are needed: start_date alone is ignored.
  GET {url}/api/v2/audio/{id}      404 no clip, 503 clip still being written

Each BirdNET-Go audio source becomes its own station in Chirp. Detections of
several birds in the same few seconds are one recording, not one each.
Written against BirdNET-Go 20260823, from its API's responses.
"""
import hashlib
import logging
import threading
from datetime import datetime, timedelta
from typing import Optional
from urllib.parse import urlsplit

import httpx

from .clip_import import ensure_device, for_each_site, import_clip, parse_time, utcnow

logger = logging.getLogger("chirp.birdnetgo_sync")

POLL_INTERVAL_SECONDS = 5 * 60
FIRST_SYNC_HOURS = 24
PAGE_SIZE = 500
MAX_PAGES = 10
MAX_CLIPS = 200                         # a sync; the rest come next time
SETTLE = timedelta(minutes=2)           # leave the newest alone until its clip is written
SAME_MOMENT = timedelta(seconds=5)
MAX_CLIP_BYTES = 100 * 1024 * 1024
PLATFORM = "BirdNET-Go"
BACKEND = "birdnetgo"


class NotReachable(Exception):
    """Shown to the person as it is."""


def clean_url(url: str) -> str:
    """'192.168.1.20:8080/ui/dashboard' -> 'http://192.168.1.20:8080'. ValueError if it isn't an address."""
    url = (url or "").strip()
    if not url:
        return ""
    if "://" not in url:
        url = "http://" + url
    try:
        p = urlsplit(url)
        ok = p.scheme in ("http", "https") and p.hostname and not p.username and not p.password
        p.port
    except ValueError:
        ok = False
    if not ok:
        raise ValueError("Enter BirdNET-Go's address, such as http://192.168.1.20:8080")
    return f"{p.scheme}://{p.netloc}"


def _key(url: str, *parts) -> str:
    return hashlib.sha256("|".join([url, *map(str, parts)]).encode()).hexdigest()[:24]


def moments(detections: list) -> list:
    """Groups detections (oldest first) from one source within SAME_MOMENT."""
    out, last = [], {}
    for d in detections:
        src = (d.get("source") or {}).get("id") or ""
        start = parse_time(d.get("beginTime")) or parse_time(d.get("timestamp"))
        g = last.get(src)
        if g and start - g["start"] <= SAME_MOMENT:
            g["detections"].append(d)
        else:
            g = {"start": start, "source": d.get("source") or {}, "detections": [d]}
            last[src] = g
            out.append(g)
    return out


def heard(detections: list) -> str:
    best = {}
    for d in detections:
        n, c = d.get("commonName"), float(d.get("confidence") or 0)
        if n and c >= best.get(n, 0):
            best[n] = c
    return "BirdNET-Go heard: " + ", ".join(f"{n} ({c:.0%})" for n, c in sorted(best.items(), key=lambda x: -x[1]))


class BirdNETGoSyncService:
    def __init__(self):
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="birdnetgo-sync")
        self._thread.start()

    def stop(self):
        self._stop.set()

    def _loop(self):
        while not self._stop.is_set():
            try:
                for_each_site(self.run_sync, "BirdNET-Go sync")
            except Exception as e:  # noqa: BLE001
                logger.warning("BirdNET-Go sync error: %s", e)
            self._stop.wait(POLL_INTERVAL_SECONDS)

    # ── API ───────────────────────────────────────────────────────────────

    def _client(self, url: str) -> httpx.Client:
        from .detection_outputs import check_target
        why = check_target(urlsplit(url).hostname, "BirdNET-Go address")
        if why:
            raise NotReachable(why)
        # No redirects: the address checked above is the one that's used.
        return httpx.Client(base_url=url + "/api/v2", timeout=30, follow_redirects=False,
                            headers={"User-Agent": "Chirp (ourchirp.com)"})

    @staticmethod
    def _get(c: httpx.Client, path: str, **params):
        try:
            r = c.get(path, params=params)
        except httpx.HTTPError as e:
            raise NotReachable(f"Couldn't reach BirdNET-Go ({e.__class__.__name__}).")
        if r.status_code != 200:
            raise NotReachable(f"BirdNET-Go answered {r.status_code}.")
        try:
            return r.json()
        except ValueError:
            raise NotReachable("That address isn't BirdNET-Go.")

    def fetch(self, c: httpx.Client, since: datetime, until: datetime) -> list:
        """Detections with since < time <= until (naive UTC), oldest first."""
        # A day either side: BirdNET-Go's dates are in its own time zone.
        dates = {"start_date": (since - timedelta(days=1)).strftime("%Y-%m-%d"),
                 "end_date": (until + timedelta(days=1)).strftime("%Y-%m-%d")}
        out = {}
        for page in range(MAX_PAGES):
            body = self._get(c, "/detections", numResults=PAGE_SIZE, offset=page * PAGE_SIZE, **dates)
            if not isinstance(body, dict) or "data" not in body:
                raise NotReachable("That address isn't BirdNET-Go.")
            rows = body["data"] or []
            times = [parse_time(d.get("timestamp")) for d in rows]
            for d, t in zip(rows, times):
                if t and since < t <= until:
                    out[d.get("id")] = (t, d)
            if len(rows) < PAGE_SIZE or any(t and t <= since for t in times):
                break
        return [d for _, d in sorted(out.values(), key=lambda x: (x[0], x[1].get("id") or 0))]

    def check(self, url: str) -> dict:
        """For Settings → Test."""
        url = clean_url(url)
        with self._client(url) as c:
            health = self._get(c, "/health")
            if not isinstance(health, dict) or "status" not in health:
                raise NotReachable("That address isn't BirdNET-Go.")
            now = utcnow()
            rows = self.fetch(c, now - timedelta(days=1), now)
        return {"ok": True, "version": health.get("version"), "detections_last_day": len(rows),
                "sources": sorted({(d.get("source") or {}).get("displayName") or "Microphone" for d in rows})}

    # ── One sync ──────────────────────────────────────────────────────────

    def run_sync(self) -> int:
        """Imports new clips for the current site. Returns how many."""
        from ..database import SessionLocal
        from ..models import AppSettings, Recording

        with SessionLocal() as db:
            s = db.query(AppSettings).filter(AppSettings.id == 1).first()
            if not s or not getattr(s, "birdnetgo_enabled", False) or not getattr(s, "birdnetgo_url", None):
                return 0
            url, cursor = s.birdnetgo_url, s.birdnetgo_cursor_at

        with self._lock:
            now = utcnow()
            since, imported, error = cursor or now - timedelta(hours=FIRST_SYNC_HOURS), 0, None
            try:
                with self._client(clean_url(url)) as c:
                    for m in moments(self.fetch(c, since, now - SETTLE))[:MAX_CLIPS]:
                        best = max(m["detections"], key=lambda d: float(d.get("confidence") or 0))
                        key = _key(url, best.get("id"), best.get("timestamp"))
                        first, last = (parse_time(m["detections"][i].get("timestamp")) for i in (0, -1))
                        with SessionLocal() as db:
                            seen = db.query(Recording.id).filter(Recording.birdnetgo_key == key).first()
                        if not seen:
                            audio = self._clip(c, m["detections"])
                            if audio is None:            # not written yet: from here next time
                                cursor = max(filter(None, [cursor, first - timedelta(seconds=1)]))
                                break
                            if audio:
                                self._import(url, m, key, audio)
                                imported += 1
                        cursor = max(filter(None, [cursor, last]))
            except (NotReachable, ValueError) as e:
                error = str(e)
            except Exception as e:  # noqa: BLE001
                logger.warning("BirdNET-Go sync stopped: %s", e)
                error = "A clip couldn't be imported; Chirp will try again."
            self._record(error, cursor)
            if imported:
                logger.info("BirdNET-Go: imported %d clip(s)", imported)
            return imported

    def _clip(self, c: httpx.Client, detections: list) -> Optional[bytes]:
        """The surest detection's clip; b"" if none was kept, None if it isn't ready."""
        for d in sorted(detections, key=lambda d: -float(d.get("confidence") or 0)):
            try:
                with c.stream("GET", f"/audio/{int(d['id'])}") as r:
                    if r.status_code == 503:
                        return None
                    if r.status_code == 404:
                        continue
                    if r.status_code != 200:
                        raise NotReachable(f"BirdNET-Go answered {r.status_code} for a clip.")
                    buf = bytearray()
                    for chunk in r.iter_bytes():
                        buf += chunk
                        if len(buf) > MAX_CLIP_BYTES:
                            break
                    if len(buf) <= MAX_CLIP_BYTES:
                        return bytes(buf)
            except httpx.HTTPError as e:
                raise NotReachable(f"Couldn't reach BirdNET-Go ({e.__class__.__name__}).")
        return b""

    def _import(self, url: str, m: dict, key: str, audio: bytes) -> None:
        from ..database import SessionLocal
        name = (m["source"].get("displayName") or "").strip() or "BirdNET-Go"
        with SessionLocal() as db:
            device = ensure_device(db, f"birdnetgo:{_key(url, m['source'].get('id'))}", name[:80], PLATFORM, BACKEND)
            db.commit()
            device_id = device.id
        import_clip(audio, m["start"], device_id, birdnetgo_key=key, notes=heard(m["detections"]))

    def _record(self, error: Optional[str], cursor: Optional[datetime]):
        from ..database import SessionLocal
        from ..models import AppSettings, Device
        with SessionLocal() as db:
            s = db.query(AppSettings).filter(AppSettings.id == 1).first()
            s.birdnetgo_last_sync_at = utcnow()
            s.birdnetgo_last_sync_error = error[:500] if error else None
            if cursor:
                s.birdnetgo_cursor_at = cursor
            # BirdNET-Go answering is what "online" means, birds or not.
            for d in db.query(Device).filter(Device.birdnet_backend == BACKEND).all():
                d.status = "offline" if error else "online"
                if not error:
                    d.last_seen = utcnow()
            db.commit()


_service: Optional[BirdNETGoSyncService] = None


def get_sync_service() -> BirdNETGoSyncService:
    global _service
    if _service is None:
        _service = BirdNETGoSyncService()
    return _service
