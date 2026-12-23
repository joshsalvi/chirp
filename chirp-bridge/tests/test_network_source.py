"""Virtual Stations milestone 1: probe and reader against local streams."""
import http.server
import shutil
import subprocess
import threading
import time
from functools import partial

import pytest

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="needs ffmpeg")


@pytest.fixture(scope="module")
def served(tmp_path_factory):
    d = tmp_path_factory.mktemp("streams")
    run = lambda *a: subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *a], check=True)
    run("-f", "lavfi", "-i", "sine=f=3000:d=6", "-ar", "44100", "-c:a", "aac", str(d / "a.m4a"))
    run("-f", "lavfi", "-i", "sine=f=1000:d=6", "-ar", "8000", "-c:a", "pcm_mulaw", "-f", "wav", str(d / "ulaw.wav"))
    run("-f", "lavfi", "-i", "testsrc=d=3:s=160x120", str(d / "v.mp4"))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), partial(http.server.SimpleHTTPRequestHandler, directory=str(d)))
    srv.RequestHandlerClass.log_message = lambda *a: None
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def test_probe_cases(served):
    from chirp_bridge.network_source import probe
    ok = probe(f"{served}/a.m4a", listen_seconds=2)
    assert ok.ok and ok.codec == "aac" and ok.level_dbfs > -40 and not ok.advice
    low = probe(f"{served}/ulaw.wav", listen_seconds=2)
    assert low.ok and low.source_rate == 8000 and "8 kHz" in low.advice[0]
    vid = probe(f"{served}/v.mp4", listen_seconds=2)
    assert not vid.ok and vid.has_video and "isn't sending audio" in vid.error
    assert not probe(f"{served}/nope.m4a", listen_seconds=1).ok


def test_url_rules():
    from chirp_bridge.network_source import check_url, redact
    assert redact("rtsp://admin:pw@10.0.0.5:554/s1") == "rtsp://***@10.0.0.5:554/s1"
    for bad in ("file:///etc/passwd", "concat:a|b", "", "pipe:0"):
        with pytest.raises(ValueError):
            check_url(bad)


def test_reader_streams_blocks(served):
    from chirp_bridge.network_source import NetworkAudioSource
    got = []
    s = NetworkAudioSource("t", f"{served}/a.m4a", 48000, lambda b: got.append(len(b)))
    s.start()
    deadline = time.time() + 10
    while sum(got) < 48000 * 4 and time.time() < deadline:
        time.sleep(0.2)
    s.stop()
    assert sum(got) >= 48000 * 4 and s.frames_total >= 48000 * 4


def test_gate_cuts_events_with_pre_roll():
    import numpy as np
    from chirp_bridge.bridge import CameraStation, GateSettings, RATE
    from chirp_bridge.network_source import BLOCK_SECONDS
    sent = []
    st = CameraStation({"name": "Cam", "url": "rtsp://x/y", "api_key": "k"}, "https://example.org", GateSettings(),
                       uploader=lambda name, wav, meta: sent.append((name, len(wav), meta)))
    n = int(RATE * BLOCK_SECONDS)
    rng = np.random.default_rng(0)
    quiet = lambda: (rng.standard_normal(n) * 0.001).astype(np.float32)
    t = np.arange(n) / RATE
    chirp = (0.3 * np.sin(2 * np.pi * 4000 * t)).astype(np.float32)
    for _ in range(80):              # 20 s of background: no event
        st.on_frames(quiet())
    assert st.events == 0 and st.gate.floor_db is not None
    for _ in range(8):               # 2 s call
        st.on_frames(chirp + quiet())
    for _ in range(12):              # 3 s quiet ends it
        st.on_frames(quiet())
    deadline = time.time() + 3
    while not sent and time.time() < deadline:
        time.sleep(0.05)
    assert st.events == 1 and len(sent) == 1
    meta = sent[0][2]
    assert meta["detections"] == [] and meta["source_type"] == "virtual_network_station"
    assert 6.5 <= meta["duration_seconds"] <= 7.5     # 3 s pre-roll + 2 s call + 2 s tail
    for _ in range(40):              # steady hum at the same level: floor adapts, no new event
        st.on_frames(quiet())
    assert st.events == 1


def test_speech_flag_in_metadata():
    import numpy as np
    from chirp_bridge.bridge import CameraStation, GateSettings, RATE
    from chirp_bridge.voice import VoiceCheck

    class FakeVoice:
        def speech_seconds(self, samples, rate):
            return 1.4
    sent = []
    st = CameraStation({"name": "Cam", "url": "rtsp://x/y", "api_key": "k"}, "https://example.org", GateSettings(),
                       uploader=lambda n, w, m: sent.append(m), voice=FakeVoice())
    st._send(np.zeros(RATE * 4, dtype=np.float32), time.time())
    assert sent[0]["privacy"] == {"speech": True, "speech_seconds": 1.4} and st.voiced == 1
    off = VoiceCheck("/nonexistent/model.onnx")
    assert not off.available and off.speech_seconds(np.zeros(RATE, dtype=np.float32), RATE) is None


def test_silero_ignores_birdlike_sounds():
    import os
    import numpy as np
    from chirp_bridge.voice import VoiceCheck
    path = os.environ.get("CHIRP_VAD_MODEL", "/app/models/silero_vad.onnx")
    v = VoiceCheck(path)
    if not v.available:
        pytest.skip("Silero model not installed")
    r = 48000
    t = np.arange(r * 6) / r
    for x in (0.3 * np.sin(2 * np.pi * 4000 * t) * (np.sin(2 * np.pi * 2 * t) > 0.3),
              0.4 * np.sin(2 * np.pi * 400 * t) * ((t % 1.5) < 0.5),
              np.random.default_rng(1).standard_normal(len(t)) * 0.01):
        assert not v.has_speech(x.astype(np.float32), r)


def test_rtsp_uses_timeout_and_keeps_the_telling_error():
    from chirp_bridge.network_source import _timeout_opt, _better_error, OPEN_TIMEOUT
    assert OPEN_TIMEOUT >= 30
    assert _timeout_opt("rtsp://h/x", 30) == ["-timeout", "30000000"]
    assert _timeout_opt("http://h/x.mp3", 5) == ["-rw_timeout", "5000000"]
    tcp = "rtsp://h/x: Connection timed out"
    udp = "method SETUP failed: 461 Unsupported transport\nProtocol not supported"
    assert _better_error(tcp, udp) == tcp                    # UDP's 461 never hides the TCP reason
    assert _better_error(udp, tcp) == tcp
    assert _better_error(None, udp) == udp
