"""Milestone 3: discovery parsing, brand addresses, listening hours."""
import time


def test_parse_onvif_reply():
    from chirp_bridge.discover import parse_reply
    xml = ('<d:ProbeMatch><d:Scopes>onvif://www.onvif.org/type/video_encoder onvif://www.onvif.org/name/Reolink '
           'onvif://www.onvif.org/hardware/RLC-810A onvif://www.onvif.org/location/</d:Scopes></d:ProbeMatch>')
    c = parse_reply(xml, "192.168.1.50")
    assert c == {"ip": "192.168.1.50", "name": "Reolink", "model": "RLC-810A", "brand": "reolink"}


def test_candidate_urls_brand_first_and_encoded():
    from chirp_bridge.discover import candidate_urls
    urls = candidate_urls("10.0.0.5", "admin", "p@ss:w/rd", "hikvision")
    assert urls[0] == "rtsp://admin:p%40ss%3Aw%2Frd@10.0.0.5:554/Streaming/Channels/101"
    assert len(urls) == len(set(urls)) and any("h264Preview_01_main" in u for u in urls)
    assert candidate_urls("10.0.0.5", "", "", "tapo")[0] == "rtsp://10.0.0.5:554/stream1"


def test_hours():
    from chirp_bridge.bridge import in_hours, parse_hours
    day = parse_hours("05:00-21:30")
    assert in_hours(day, 5 * 60) and not in_hours(day, 21 * 60 + 30) and not in_hours(day, 2 * 60)
    night = parse_hours("20:00-06:00")
    assert in_hours(night, 23 * 60) and in_hours(night, 60) and not in_hours(night, 12 * 60)
    assert parse_hours(None) is None and in_hours(None, 0)


def test_schedule_starts_and_stops_stream():
    from chirp_bridge.bridge import CameraStation, GateSettings
    st = CameraStation({"name": "Cam", "url": "rtsp://x/y", "api_key": "k", "hours": "05:00-21:00"},
                       "https://example.org", GateSettings(), uploader=lambda *a: None)
    calls = []
    st.source.start = lambda: calls.append("start")
    st.source.stop = lambda: calls.append("stop")
    noon = time.struct_time((2026, 12, 22, 12, 0, 0, 1, 356, 0))
    night = time.struct_time((2026, 12, 22, 23, 0, 0, 1, 356, 0))
    st.apply_schedule(noon); st.apply_schedule(noon); st.apply_schedule(night); st.apply_schedule(night)
    assert calls == ["start", "stop"] and st.source.state == "sleeping"


def test_duty_cycle():
    from chirp_bridge.bridge import CameraStation, GateSettings, parse_duty
    import pytest
    assert parse_duty("30/300") == (30, 300) and parse_duty(None) is None
    for bad in ("5/300", "300/30", "x"):
        with pytest.raises(SystemExit):
            parse_duty(bad)
    st = CameraStation({"name": "Cam", "url": "rtsp://x/y", "api_key": "k", "duty": "30/300"},
                       "https://example.org", GateSettings(), uploader=lambda *a: None)
    calls = []
    st.source.start = lambda: calls.append("start")
    st.source.stop = lambda: calls.append("stop")
    base = 1_766_400_000 - (1_766_400_000 % 300)        # a cycle start
    st.apply_schedule(time.localtime(base + 5))         # inside the 30 s
    st.apply_schedule(time.localtime(base + 40))        # after it
    st.apply_schedule(time.localtime(base + 305))       # next cycle
    assert calls == ["start", "stop", "start"]


def test_parse_mdns_answer():
    import socket
    import struct
    from chirp_bridge.discover import _qname, parse_mdns
    inst = "backyard-mic._rtsp._tcp.local"
    def rr(name, rtype, rdata):
        return _qname(name) + struct.pack("!HHIH", rtype, 1, 120, len(rdata)) + rdata
    txt = b"".join(bytes([len(x)]) + x for x in (b"path=/mic",))
    pkt = struct.pack("!6H", 0, 0x8400, 0, 4, 0, 0) + \
        rr("_rtsp._tcp.local", 12, _qname(inst)) + \
        rr(inst, 33, struct.pack("!HHH", 0, 0, 8554) + _qname("zero.local")) + \
        rr(inst, 16, txt) + rr("zero.local", 1, socket.inet_aton("192.168.1.77"))
    got = parse_mdns(pkt, "192.168.1.77")
    assert got == [{"ip": "192.168.1.77", "name": "backyard-mic", "model": None, "brand": None,
                    "url": "rtsp://192.168.1.77:8554/mic", "via": "mdns"}]
    assert parse_mdns(b"\x00\x01", "1.2.3.4") == []


def test_home_assistant_options_load(tmp_path):
    import json
    from chirp_bridge.bridge import CameraStation, GateSettings, load_config
    opts = {"server_url": "https://ourchirp.com", "speech_filter": True,
            "cameras": [{"name": "Back", "url": "rtsp://u:p@10.0.0.5:554/s", "api_key": "k", "hours": "05:00-21:00"}]}
    p = tmp_path / "options.json"
    p.write_text(json.dumps(opts))
    cfg = load_config(str(p))
    st = CameraStation(cfg["cameras"][0], cfg["server_url"], GateSettings(), uploader=lambda *a: None)
    assert st.hours == (300, 1260) and st.duty is None


def test_flac_roundtrip_and_version_gate():
    import io
    import numpy as np
    import soundfile as sf
    from chirp_bridge.bridge import flac_bytes, server_takes_flac
    t = np.arange(48000 * 2) / 48000
    x = (0.3 * np.sin(2 * np.pi * 3000 * t)).astype(np.float32)
    b = flac_bytes(x, 48000)
    assert b[:4] == b"fLaC"
    y, sr = sf.read(io.BytesIO(b), dtype="int16")
    assert sr == 48000 and np.array_equal(y, (np.clip(x, -1, 1) * 32767).astype("<i2"))
    assert server_takes_flac("0.6.5.x") and server_takes_flac("1.0.0.a")
    assert not server_takes_flac("0.6.4.zz") and not server_takes_flac("") and not server_takes_flac(None)


def test_config_problems_are_plain():
    from chirp_bridge.bridge import config_problems
    ok = {"server_url": "https://ourchirp.com", "cameras": [{"name": "Iota", "url": "rtsp://a:b@192.168.1.224:8554/x?audio", "api_key": "k"}]}
    assert config_problems(ok) == []
    bad = {"server_url": "", "cameras": [
        {"name": "rtsp://a:b@h/x", "url": "", "api_key": ""},
        {"name": "C", "url": "rtsp://USER:PASSWORD@CAMERA-IP:554/stream1", "api_key": "k"},
        {"name": "D", "url": "file:///etc/passwd", "api_key": "k"}]}
    msgs = " | ".join(config_problems(bad))
    for frag in ("CHIRP_SERVER_URL is empty", "looks like a stream address", "CAMERA_URL is empty",
                 "STATION_KEY is empty", "still the example address", "Unsupported stream address"):
        assert frag in msgs, frag
