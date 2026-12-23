"""
Chirp Network Bridge (Virtual Stations, milestone 1).

Runs on the home network (Docker, or any machine with FFmpeg), reads the
audio of each configured camera or stream, and sends only the moments with
sound in them to a Chirp server, outbound over HTTPS. Each camera is its own
station: it pairs with its own station key, so its recordings land in the
timeline, life list and alerts like any Chirp station's. The server runs
BirdNET on every clip (the bridge needs no AI and no GPU).

Per camera:
  NetworkAudioSource (network_source.py) -> 0.25 s blocks at 48 kHz
  -> ring buffer (pre_roll + 60 s)
  -> energy gate: 1.2-10 kHz band energy against an adaptive noise floor
  -> event: pre-roll + sound + 2 s tail (max 15 s) -> WAV -> upload

Quiet, steady rain or wind hum, and night silence never leave the house.
Written for Chirp from scratch; no code from other projects.
"""
from __future__ import annotations

import io
import json
import logging
import os
import socket
import threading
import time
import wave
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import List, Optional

import numpy as np

from .network_source import BLOCK_SECONDS, NetworkAudioSource, redact
from .voice import MIN_SPEECH_S, VoiceCheck

__version__ = "0.7.0"
logger = logging.getLogger("chirp_bridge")
RATE = 48000


@dataclass
class GateSettings:
    band_lo: float = 1200.0
    band_hi: float = 10000.0
    trigger_db: float = 8.0          # above the noise floor
    pre_roll: float = 3.0
    tail: float = 2.0                # quiet time that ends an event
    max_event: float = 15.0
    min_event: float = 3.0           # clips shorter than this are padded with post-roll
    floor_adapt: float = 0.02        # EMA step for the noise floor on quiet blocks


class EnergyGate:
    """Band energy per block against an adaptive floor. Decides when an
    event starts and ends; knows nothing about networks or files."""

    def __init__(self, rate: int, s: GateSettings):
        self.s = s
        n = int(rate * BLOCK_SECONDS)
        freqs = np.fft.rfftfreq(n, 1 / rate)
        self._band = (freqs >= s.band_lo) & (freqs <= s.band_hi)
        self._win = np.hanning(n).astype(np.float32)
        self._n = n
        self.floor_db: Optional[float] = None

    def level_db(self, block: np.ndarray) -> float:
        if len(block) != self._n:
            block = np.resize(block, self._n)
        spec = np.abs(np.fft.rfft(block * self._win)) ** 2
        e = float(spec[self._band].mean()) + 1e-20
        return 10 * np.log10(e)

    def is_loud(self, db: float) -> bool:
        if self.floor_db is None:
            self.floor_db = db
            return False
        loud = db > self.floor_db + self.s.trigger_db
        if not loud:                        # learn the floor from quiet blocks only
            self.floor_db += self.s.floor_adapt * (db - self.floor_db)
        return loud


def parse_hours(spec) -> Optional[tuple]:
    """"05:00-21:30" -> (300, 1290) minutes; overnight spans like
    "20:00-06:00" work too. None means always."""
    if not spec:
        return None
    try:
        a, b = [x.strip() for x in str(spec).split("-")]
        to_min = lambda t: int(t.split(":")[0]) * 60 + int(t.split(":")[1] if ":" in t else 0)
        return (to_min(a) % 1440, to_min(b) % 1440)
    except (ValueError, IndexError):
        raise SystemExit(f"hours must look like 05:00-21:30, got {spec!r}")


def parse_duty(spec) -> Optional[tuple]:
    """"30/300": listen 30 s out of every 300 s (for battery or metered
    cameras); the stream is closed in between. None means always."""
    if not spec:
        return None
    try:
        on, every = [int(x) for x in str(spec).split("/")]
        if not 10 <= on < every:
            raise ValueError
        return (on, every)
    except ValueError:
        raise SystemExit(f"duty must look like 30/300 (seconds on / every, at least 10 s on), got {spec!r}")


def in_hours(hours: Optional[tuple], minute_of_day: int) -> bool:
    if hours is None:
        return True
    a, b = hours
    return a <= minute_of_day < b if a < b else (minute_of_day >= a or minute_of_day < b)


def flac_bytes(samples: np.ndarray, rate: int) -> bytes:
    """Lossless FLAC of the clip (about a third of the WAV's size for outdoor
    audio; BirdNET scores are identical, see docs/VIRTUAL_STATIONS_PLAN.md)."""
    import os
    import shutil
    import subprocess
    import tempfile
    pcm = (np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes()
    # A file, not a pipe: ffmpeg seeks back to write the sample count in the header.
    fd, path = tempfile.mkstemp(suffix=".flac")
    os.close(fd)
    try:
        r = subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-y", "-loglevel", "error", "-f", "s16le",
                            "-ar", str(rate), "-ac", "1", "-i", "pipe:0", "-c:a", "flac", path],
                           input=pcm, capture_output=True, timeout=60)
        if r.returncode != 0:
            raise RuntimeError(r.stderr.decode(errors="replace")[:200] or "flac encode failed")
        with open(path, "rb") as f:
            return f.read()
    finally:
        os.unlink(path)


def config_problems(cfg: dict) -> list[str]:
    """Plain-language setup mistakes, checked before anything starts."""
    from .network_source import check_url
    out = []
    if not (cfg.get("server_url") or "").strip():
        out.append("CHIRP_SERVER_URL is empty: set it to your Chirp address, e.g. https://ourchirp.com.")
    cams = cfg.get("cameras") or []
    if not cams:
        out.append("No cameras set: give CAMERA_URL and STATION_KEY, or list cameras in bridge.yaml.")
    for i, c in enumerate(cams, 1):
        who = f"Camera {i} ({c.get('name')})" if c.get("name") else f"Camera {i}"
        url, name = (c.get("url") or "").strip(), c.get("name") or ""
        if "://" in name or "@" in name:
            out.append(f"{who}: the name looks like a stream address. Put the address in CAMERA_URL and use a plain name.")
        if not url:
            out.append(f"{who}: CAMERA_URL is empty. Paste the camera's stream address (rtsp://…).")
        elif "CAMERA-IP" in url.upper() or "USER:PASSWORD" in url.upper():
            out.append(f"{who}: CAMERA_URL is still the example address. Replace it with your camera's.")
        else:
            try:
                check_url(url)
            except ValueError as e:
                out.append(f"{who}: {e}")
        if not (c.get("api_key") or "").strip():
            out.append(f"{who}: STATION_KEY is empty. Make one in Chirp: Devices → Add a station → Camera or network mic.")
    return out


def server_takes_flac(version: str) -> bool:
    """Chirp servers accept FLAC uploads from 0.6.6.b."""
    try:
        parts = [int(x) for x in version.split(".")[:3]]
    except (ValueError, AttributeError):
        return False
    return parts >= [0, 6, 5]


def wav_bytes(samples: np.ndarray, rate: int) -> bytes:
    pcm = (np.clip(samples, -1, 1) * 32767).astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())
    return buf.getvalue()


class CameraStation:
    """One camera: reader, gate, event cutter, uploader."""

    def __init__(self, cfg: dict, server_url: str, gate: GateSettings, uploader=None, verify_tls: bool = True,
                 voice: Optional[VoiceCheck] = None):
        self.name = cfg["name"]
        self.url = cfg["url"]
        self.api_key = cfg["api_key"]
        self.server_url = server_url.rstrip("/")
        self.hours = parse_hours(cfg.get("hours"))
        self.duty = parse_duty(cfg.get("duty"))
        self.verify_tls = verify_tls
        self.upload_format = (cfg.get("upload_format") or "auto").lower()   # auto | flac | wav
        self.s = gate
        self.gate = EnergyGate(RATE, gate)
        keep = int((gate.pre_roll + 60) / BLOCK_SECONDS)
        self.ring: deque = deque(maxlen=keep)
        self.event: Optional[List[np.ndarray]] = None
        self.event_start: Optional[float] = None
        self.quiet_blocks = 0
        self.events = self.uploaded = self.failed = self.voiced = 0
        self.voice = voice
        self.level_dbfs: Optional[float] = None
        self.probe_info: Optional[dict] = None
        self.upload = uploader or self._upload
        self.source = NetworkAudioSource(self.name, self.url, RATE, self.on_frames, self._on_state)

    # ── audio path ──────────────────────────────────────────────────────
    def on_frames(self, block: np.ndarray) -> None:
        now = time.time()
        rms = float(np.sqrt(np.mean(np.square(block, dtype=np.float64)))) if len(block) else 0.0
        self.level_dbfs = round(20 * np.log10(rms), 1) if rms > 0 else -120.0
        loud = self.gate.is_loud(self.gate.level_db(block))
        if self.event is None:
            self.ring.append(block)
            if loud:
                n_pre = int(self.s.pre_roll / BLOCK_SECONDS)
                self.event = list(self.ring)[-(n_pre + 1):]
                self.event_start = now - len(self.event) * BLOCK_SECONDS
                self.quiet_blocks = 0
            return
        self.event.append(block)
        self.quiet_blocks = 0 if loud else self.quiet_blocks + 1
        length = len(self.event) * BLOCK_SECONDS
        tail_done = self.quiet_blocks * BLOCK_SECONDS >= self.s.tail and length >= self.s.min_event
        if tail_done or length >= self.s.max_event:
            self._finish()

    def _finish(self) -> None:
        samples, started = np.concatenate(self.event), self.event_start
        self.event, self.event_start = None, None
        self.ring.clear()
        self.events += 1
        threading.Thread(target=self._send, args=(samples, started), daemon=True).start()

    def _send(self, samples: np.ndarray, started: float) -> None:
        ts = datetime.fromtimestamp(started, tz=timezone.utc)
        meta = {
            "trigger_timestamp_utc": ts.isoformat(),
            "duration_seconds": round(len(samples) / RATE, 3),
            "sample_rate": RATE, "channels": 1, "device_count": 1,
            "pre_roll_seconds": self.s.pre_roll,
            "detections": [],                       # the server runs BirdNET
            "source_type": "virtual_network_station",
            "source_name": self.name,
            "bridge_version": __version__,
        }
        if self.voice is not None:
            secs = self.voice.speech_seconds(samples, RATE)
            if secs is not None:
                speech = secs >= MIN_SPEECH_S
                meta["privacy"] = {"speech": speech, "speech_seconds": secs}
                self.voiced += int(speech)
        stem = f"{self.name.replace(' ', '_')}_{ts.strftime('%Y%m%d_%H%M%S')}"
        try:
            if self.upload_format == "flac":
                self.upload(stem + ".flac", flac_bytes(samples, RATE), meta)
            else:
                self.upload(stem + ".wav", wav_bytes(samples, RATE), meta)
            self.uploaded += 1
        except Exception as e:  # noqa: BLE001
            self.failed += 1
            logger.warning("%s: upload failed: %s", self.name, e)

    # ── server ──────────────────────────────────────────────────────────
    def _upload(self, filename: str, wav: bytes, meta: dict) -> None:
        import requests
        r = requests.post(f"{self.server_url}/api/v1/recordings/upload",
                          headers={"X-API-Key": self.api_key},
                          files={"file": (filename, wav, "audio/flac" if filename.endswith(".flac") else "audio/wav")},
                          data={"metadata": json.dumps(meta)}, timeout=60, verify=self.verify_tls)
        if r.status_code >= 300:
            raise RuntimeError(f"HTTP {r.status_code}: {r.text[:200]}")

    def pair(self) -> None:
        import requests
        r = requests.post(f"{self.server_url}/api/v1/devices/pair", timeout=20, verify=self.verify_tls, json={
            "api_key": self.api_key, "name": self.name, "hostname": socket.gethostname(),
            "platform": "Chirp Bridge (network camera)", "mic_count": 1, "mic_names": [self.name],
            "birdnet_backend": "bridge", "device_version": f"bridge {__version__}"})
        if r.status_code >= 300:
            raise RuntimeError(f"pairing failed: HTTP {r.status_code}: {r.text[:200]}")
        self.device_id = r.json().get("device_id")
        if self.upload_format == "auto":
            try:
                v = requests.get(f"{self.server_url}/api/v1/health", timeout=15, verify=self.verify_tls).json().get("version", "")
            except Exception:  # noqa: BLE001
                v = ""
            self.upload_format = "flac" if server_takes_flac(v) else "wav"
            logger.info("%s: uploading %s (server %s)", self.name, self.upload_format.upper(), v or "unknown")

    def check_stream(self) -> None:
        """One setup check at start (codec, rate, advice) for the Devices page."""
        from .network_source import probe
        try:
            r = probe(self.url, listen_seconds=1.5)
            self.probe_info = {"ok": r.ok, "codec": r.codec, "source_rate": r.source_rate,
                               "transport": r.transport, "error": r.error, "advice": r.advice}
        except Exception as e:  # noqa: BLE001
            self.probe_info = {"ok": False, "error": str(e)[:200], "advice": []}

    def heartbeat(self) -> None:
        """Keeps the station online in Chirp between clips (every minute)."""
        if not getattr(self, "device_id", None):
            return
        import requests
        try:
            requests.post(f"{self.server_url}/api/v1/devices/{self.device_id}/heartbeat", timeout=15,
                          verify=self.verify_tls, headers={"X-API-Key": self.api_key},
                          json={"status": "online" if self.source.state == "connected" else "degraded",
                                "birdnet_backend": "bridge", "source_status": self.status(public=True)})
        except Exception as e:  # noqa: BLE001
            logger.debug("%s: heartbeat failed: %s", self.name, e)

    def _on_state(self, state: str, error: Optional[str]) -> None:
        logger.info("%s: %s%s", self.name, state, f" ({error})" if error else "")

    def start(self) -> None:
        self.running = True
        self.source.start()

    def stop(self) -> None:
        self.running = False
        self.source.stop()

    def apply_schedule(self, now: Optional[time.struct_time] = None) -> None:
        """Listen only inside the camera's hours (bridge's local time), and
        with a duty cycle only for its "on" seconds. The stream is closed the
        rest of the time, freeing the camera's stream slot."""
        t = now or time.localtime()
        want = not getattr(self, "paused", False) and in_hours(self.hours, t.tm_hour * 60 + t.tm_min)
        if want and self.duty:
            on, every = self.duty
            want = (int(time.mktime(t)) % every) < on
        if want and not getattr(self, "running", False):
            self.start()
        elif not want and getattr(self, "running", False):
            self.stop()
            self.source._set("paused" if getattr(self, "paused", False) else "sleeping")

    def status(self, public: bool = False) -> dict:
        """public=True leaves out the stream address (it stays at home)."""
        base = {} if public else {"name": self.name, "url": redact(self.url)}
        p = self.probe_info or {}
        return {**base, "state": self.source.state, "level_dbfs": self.level_dbfs,
                "codec": p.get("codec"), "source_rate": p.get("source_rate"), "advice": p.get("advice") or [],
                "bridge_version": __version__,
                "error": self.source.error or p.get("error"), "noise_floor_db": None if self.gate.floor_db is None else round(float(self.gate.floor_db), 1),
                "events": self.events, "uploaded": self.uploaded, "failed": self.failed, "with_speech": self.voiced}


def load_config(path: str) -> dict:
    """bridge.yaml if it exists; otherwise one camera from environment
    variables (CHIRP_SERVER_URL, CAMERA_NAME, CAMERA_URL, STATION_KEY), the
    easy path for Unraid and other container UIs."""
    import yaml
    if os.path.exists(path):
        with open(path) as f:
            cfg = yaml.safe_load(f) or {}
    else:
        e = os.environ
        cfg = {"server_url": e.get("CHIRP_SERVER_URL", "https://ourchirp.com"),
               "cameras": [{"name": e.get("CAMERA_NAME", "Camera"), "url": e.get("CAMERA_URL"),
                            "api_key": e.get("STATION_KEY")}] if e.get("CAMERA_URL") else []}
    cfg.setdefault("cameras", [])
    if not cfg.get("server_url") and cfg["cameras"]:
        raise SystemExit("config needs server_url")
    for c in cfg["cameras"]:
        for k in ("name", "url", "api_key"):
            if not c.get(k):
                raise SystemExit(f"camera {c.get('name') or '?'} is missing {k}")
    return cfg


def main(argv=None) -> None:
    import argparse
    ap = argparse.ArgumentParser(description="Chirp Network Bridge")
    ap.add_argument("--config", default=os.environ.get("CHIRP_BRIDGE_CONFIG", "/config/bridge.yaml"))
    ap.add_argument("--probe", metavar="URL", help="check one stream and exit")
    ap.add_argument("--discover", action="store_true", help="list ONVIF cameras on this network and exit")
    ap.add_argument("--find", nargs=3, metavar=("IP", "USER", "PASSWORD"), help="try the usual stream addresses on one camera")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if a.discover:
        from .discover import discover
        cams = discover()
        print(json.dumps(cams, indent=2) if cams else "Nothing answered (ONVIF or mDNS). Run the bridge with --network host, and check ONVIF is on in the camera's app.")
        return
    if a.find:
        from .discover import try_brands
        print(json.dumps(try_brands(*a.find), indent=2))
        return
    if a.probe:
        from .network_source import probe
        try:
            print(json.dumps(probe(a.probe).to_dict(), indent=2))
        except ValueError as e:
            raise SystemExit(str(e))
        return
    cfg = load_config(a.config)
    if cfg["cameras"]:
        problems = config_problems(cfg)
        if problems:
            for msg in problems:
                logger.error(msg)
            raise SystemExit("Fix the settings above and start the bridge again.")
    from .fleet import Fleet, Store
    store = Store(os.environ.get("BRIDGE_DATA", "/data"))
    gate = GateSettings(**(cfg.get("gate") or {}))
    use_voice = cfg.get("speech_filter", store.data.get("speech_filter", True))
    voice = VoiceCheck() if use_voice else None

    def make(c: dict):
        # Page cameras carry the server they were added to; file cameras use the file's.
        return CameraStation(c, c.get("server_url") or cfg.get("server_url") or "https://ourchirp.com",
                             gate, verify_tls=cfg.get("verify_tls", True), voice=voice)

    fleet = Fleet(make)
    for i, c in enumerate(cfg["cameras"]):
        fleet.add({**c, "id": f"file-{i}"}, source="file")
    for c in store.data["cameras"]:
        if store.data.get("server_url"):
            fleet.add({**c, "server_url": store.data["server_url"]})
    port = int(os.environ.get("BRIDGE_UI_PORT", "8095") or 0)
    page = None
    if port:
        from .web import start_page
        page = start_page(store, fleet, port)
    elif not cfg["cameras"]:
        raise SystemExit("No cameras: set CAMERA_URL and STATION_KEY, list cameras in bridge.yaml, or turn on the web page (BRIDGE_UI_PORT).")
    try:
        n = 0
        while True:
            # Schedules every 5 s; check-ins every 10 s for the first 5 minutes
            # (Add a camera shows a live level while you set it up), then every minute.
            time.sleep(5)
            n += 1
            fleet.tick(n)
            if page and n % 12 == 1:
                page.bridge_heartbeat()
            if n % 60 == 0:
                logger.info("status %s", json.dumps([st.status() for _, st in fleet.snapshot()]))
    except KeyboardInterrupt:
        fleet.stop_all()

if __name__ == "__main__":
    main()
