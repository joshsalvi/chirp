"""
Network audio sources (Virtual Stations, milestone 1).

Reads the audio track of an RTSP/RTSPS camera, an NVR or go2rtc/Frigate
restream, or any stream FFmpeg can open, and hands out mono float32 frames
at the pipeline rate, the same shape a USB mic stream produces. Written for
Chirp from scratch; no code from other projects.

  probe(url)            one-shot check for the setup screen: can we connect,
                        is there an audio track, what codec and rate, is any
                        sound arriving (level in dBFS), plus plain-English
                        advice (no audio track, 8 kHz voice codec).
  NetworkAudioSource    a supervised FFmpeg reader with reconnect/backoff
                        that calls on_frames(samples) for each block.

Transport and track fallbacks, tried in order until one decodes audio:
  1. RTSP over TCP, audio only (-allowed_media_types audio: video is
     never set up)
  2. RTSP over TCP, full stream with video dropped after demux (some
     cameras refuse SETUP when the video track is left out)
  3. RTSP over UDP, audio only
Non-RTSP URLs (http, hls, icecast, files) skip the transport flags.

Credentials in the URL are never logged: redact() replaces them.
"""
from __future__ import annotations

import json
import logging
import math
import re
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass, field
from typing import Callable, List, Optional
from urllib.parse import urlsplit, urlunsplit

import numpy as np

logger = logging.getLogger(__name__)

ALLOWED_SCHEMES = ("rtsp", "rtsps", "http", "https", "rtmp", "srt", "udp", "tcp")
VOICE_CODECS = ("pcm_mulaw", "pcm_alaw", "g722", "g726", "g726le", "adpcm_g726")
BLOCK_SECONDS = 0.25


def redact(url: str) -> str:
    """URL with any user:password replaced, for logs and error text."""
    try:
        p = urlsplit(url)
        if p.username or p.password:
            host = p.hostname or ""
            if p.port:
                host += f":{p.port}"
            return urlunsplit((p.scheme, "***@" + host, p.path, p.query, ""))
    except ValueError:
        pass
    return url


def check_url(url: str) -> str:
    """Raise ValueError for anything but a stream URL (no file:, pipe:,
    concat: or other FFmpeg protocols that read local files)."""
    scheme = (urlsplit(url or "").scheme or "").lower()
    if scheme not in ALLOWED_SCHEMES:
        raise ValueError(f"Unsupported stream address (use rtsp://, rtsps:// or http(s)://), got {scheme or 'none'}")
    return url


# Cloud relays (go2rtc in front of Abode, Ring, Wyze…) can take 10-20 s to
# answer the first request while they fetch the stream, so allow 30 s.
OPEN_TIMEOUT = 30.0


def _better_error(first: Optional[str], new: Optional[str]) -> Optional[str]:
    """Keep the most telling error across fallbacks. A server that only does
    RTSP over TCP answers the UDP try with 461, which hides the TCP reason."""
    if not first:
        return new
    if new and "461" not in new and "Unsupported transport" not in new and "Protocol not supported" not in new:
        return new if "461" in first or "Unsupported transport" in first else first
    return first


def _attempts(url: str) -> List[dict]:
    """FFmpeg input options to try, in order (see module docstring)."""
    scheme = urlsplit(url).scheme.lower()
    if scheme in ("rtsp", "rtsps"):
        return [
            {"label": "RTSP over TCP, audio only", "in": ["-rtsp_transport", "tcp", "-fflags", "nobuffer", "-allowed_media_types", "audio"], "audio_only": True},
            {"label": "RTSP over TCP, full stream", "in": ["-rtsp_transport", "tcp", "-fflags", "nobuffer"], "audio_only": False},
            {"label": "RTSP over UDP, audio only", "in": ["-rtsp_transport", "udp", "-fflags", "nobuffer", "-allowed_media_types", "audio"], "audio_only": True},
        ]
    # -re reads at playback speed: a live stream is unaffected, and a file
    # or recorded HLS doesn't race through and replay on every reconnect.
    return [{"label": "stream", "in": [], "audio_only": True, "realtime": True}]


def _timeout_opt(url: str, timeout_s: float) -> List[str]:
    """Bound a stalled open or read (microseconds) so a dead camera surfaces as
    an error, not a hang. RTSP takes -timeout; newer FFmpeg rejects rw_timeout there."""
    us = str(int(timeout_s * 1e6))
    if urlsplit(url).scheme.lower() in ("rtsp", "rtsps"):
        return ["-timeout", us]
    return ["-rw_timeout", us]


def _common_in(timeout_s: float, url: str = "") -> List[str]:
    return ["-hide_banner", "-loglevel", "error", "-nostdin"] + _timeout_opt(url, timeout_s)


def _decode_cmd(url: str, attempt: dict, rate: int, timeout_s: float, seconds: Optional[float] = None) -> List[str]:
    ff = shutil.which("ffmpeg") or "ffmpeg"
    pace = ["-re"] if attempt.get("realtime") and not seconds else []   # the reader only, not the setup check
    cmd = [ff] + _common_in(timeout_s, url) + pace + attempt["in"] + ["-i", url]
    if seconds:
        cmd += ["-t", str(seconds)]
    # -map 0:a:0 takes the first audio track; -vn/-sn/-dn drop the rest
    # before decoding, so video is never decoded even on a full-stream open.
    cmd += ["-map", "0:a:0", "-vn", "-sn", "-dn", "-ac", "1", "-ar", str(rate), "-f", "f32le", "pipe:1"]
    return cmd


@dataclass
class ProbeResult:
    ok: bool
    url: str                      # redacted
    transport: Optional[str] = None
    codec: Optional[str] = None
    source_rate: Optional[int] = None
    channels: Optional[int] = None
    has_video: bool = False
    level_dbfs: Optional[float] = None
    seconds: float = 0.0
    error: Optional[str] = None
    advice: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return self.__dict__.copy()


def _ffprobe(url: str, attempt: dict, timeout_s: float) -> dict:
    fp = shutil.which("ffprobe") or "ffprobe"
    cmd = [fp, "-hide_banner", "-loglevel", "error"] + _timeout_opt(url, timeout_s) + attempt["in"] + \
          ["-show_entries", "stream=codec_type,codec_name,sample_rate,channels", "-of", "json", url]
    r = subprocess.run(cmd, capture_output=True, timeout=timeout_s + 5)
    if r.returncode != 0:
        raise RuntimeError((r.stderr.decode(errors="replace").strip() or "could not open stream").replace(url, redact(url)))
    return json.loads(r.stdout or b"{}")


def _friendly(err: str) -> str:
    e = err.lower()
    if "401" in e or "unauthorized" in e:
        return "The camera rejected the user name or password."
    if "404" in e or "not found" in e:
        return "The camera answered, but not at that stream path. Check the path in your camera's RTSP settings."
    if "connection refused" in e:
        return "Nothing is answering on that port. Check the address and that RTSP is turned on in the camera's app."
    if "timed out" in e or "timeout" in e or "no route" in e:
        return "Couldn't reach the camera. Check the address and that this station is on the same network."
    return err


def probe(url: str, rate: int = 48000, listen_seconds: float = 3.0, timeout_s: float = OPEN_TIMEOUT) -> ProbeResult:
    """Connect, find the audio track, and decode a few seconds to prove
    sound is arriving. Tries the fallbacks in order; reports the first
    that decodes audio."""
    check_url(url)
    safe = redact(url)
    last_err = None
    for attempt in _attempts(url):
        try:
            info = _ffprobe(url, attempt, timeout_s)
        except Exception as e:  # noqa: BLE001 — reported to the user, not raised
            last_err = _better_error(last_err, str(e))
            continue
        streams = info.get("streams") or []
        audio = [s for s in streams if s.get("codec_type") == "audio"]
        has_video = any(s.get("codec_type") == "video" for s in streams)
        if not audio:
            if has_video:
                return ProbeResult(False, safe, attempt["label"], has_video=True,
                                   error="Connected to the camera, but it isn't sending audio.",
                                   advice=["Turn on the microphone or audio recording in your camera's app, then try again."])
            last_err = _better_error(last_err, "no audio or video track")
            continue
        a = audio[0]
        res = ProbeResult(True, safe, attempt["label"], codec=a.get("codec_name"),
                          source_rate=int(a.get("sample_rate") or 0) or None,
                          channels=a.get("channels"), has_video=has_video)
        try:
            r = subprocess.run(_decode_cmd(url, attempt, rate, timeout_s, listen_seconds),
                               capture_output=True, timeout=timeout_s + listen_seconds + 5)
        except subprocess.TimeoutExpired:
            last_err = _better_error(last_err, "timed out while reading audio")
            continue
        samples = np.frombuffer(r.stdout, dtype="<f4")
        res.seconds = round(len(samples) / rate, 2)
        if len(samples) < rate * 0.5:
            last_err = _better_error(last_err, (r.stderr.decode(errors="replace").strip() or "no audio decoded").replace(url, safe))
            continue
        rms = float(np.sqrt(np.mean(np.square(samples, dtype=np.float64))))
        res.level_dbfs = round(20 * math.log10(rms), 1) if rms > 0 else -120.0
        if res.level_dbfs <= -90:
            res.advice.append("The audio track is silent. Check that the camera's microphone is turned on and not muted.")
        if (res.codec in VOICE_CODECS) or (res.source_rate and res.source_rate <= 8000):
            res.advice.append("The camera sends 8 kHz voice-quality audio, which cuts off above 4 kHz, where many "
                              "songbirds sing. It works, but switch the camera's audio to AAC at 16 kHz or higher if it offers that.")
        elif res.source_rate and res.source_rate < 22050:
            res.advice.append(f"The camera sends {res.source_rate // 1000} kHz audio; very high-pitched birds may be missed.")
        return res
    return ProbeResult(False, safe, error=_friendly(last_err or "could not open stream"))


class NetworkAudioSource:
    """Supervised FFmpeg reader. Calls on_frames(float32 mono block) about
    every BLOCK_SECONDS, reconnects with backoff (2 s doubling to 60 s), and
    remembers which fallback worked so reconnects go straight to it."""

    def __init__(self, name: str, url: str, rate: int, on_frames: Callable[[np.ndarray], None],
                 on_state: Optional[Callable[[str, Optional[str]], None]] = None, timeout_s: float = OPEN_TIMEOUT):
        self.name, self.url, self.rate = name, check_url(url), rate
        self.on_frames, self.on_state = on_frames, on_state
        self.timeout_s = timeout_s
        self.state, self.error = "registered", None
        self._attempt: Optional[dict] = None
        self._round_err: Optional[str] = None
        self._proc: Optional[subprocess.Popen] = None
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self.frames_total = 0

    def _set(self, state: str, error: Optional[str] = None) -> None:
        self.state, self.error = state, error
        if self.on_state:
            try:
                self.on_state(state, error)
            except Exception:  # noqa: BLE001
                pass

    def start(self) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name=f"net-audio-{self.name}", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        p = self._proc
        if p and p.poll() is None:
            p.terminate()
            try:
                p.wait(timeout=3)
            except subprocess.TimeoutExpired:
                p.kill()
        if self._thread:
            self._thread.join(timeout=5)

    def _read_once(self, attempt: dict) -> bool:
        """Run FFmpeg until it exits. True if any audio arrived."""
        block = int(self.rate * BLOCK_SECONDS) * 4
        self._proc = subprocess.Popen(_decode_cmd(self.url, attempt, self.rate, self.timeout_s),
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0)
        got = False
        buf = b""
        try:
            while not self._stop.is_set():
                chunk = self._proc.stdout.read(block - len(buf))
                if not chunk:
                    break
                buf += chunk
                if len(buf) >= block:
                    if not got:
                        got = True
                        self._attempt = attempt
                        self._set("connected")
                    self.frames_total += len(buf) // 4
                    self.on_frames(np.frombuffer(buf, dtype="<f4").copy())
                    buf = b""
        finally:
            if self._proc.poll() is None:
                self._proc.terminate()
            err = (self._proc.stderr.read() or b"").decode(errors="replace").strip() if self._proc.stderr else ""
            if err and not self._stop.is_set():
                self._round_err = _better_error(self._round_err, err.replace(self.url, redact(self.url)))
                self.error = _friendly(self._round_err)[:300]
        return got

    def _run(self) -> None:
        backoff = 2.0
        while not self._stop.is_set():
            self._set("probing" if self._attempt is None else "reconnecting", self.error)
            order = [self._attempt] if self._attempt else _attempts(self.url)
            self._round_err = None
            got = False
            for attempt in order:
                if self._stop.is_set():
                    return
                got = self._read_once(attempt)
                if got:
                    break
            if self._stop.is_set():
                return
            if got:
                backoff = 2.0            # it ran; reconnect quickly
            else:
                self._attempt = None     # nothing worked: retry every fallback
                self._set("faulted", self.error or "no audio from stream")
            self._stop.wait(backoff)
            backoff = min(60.0, backoff * 2)


if __name__ == "__main__":       # python -m chirp_bridge.network_source rtsp://… : the setup check from a shell
    import sys
    print(json.dumps(probe(sys.argv[1]).to_dict(), indent=2))
