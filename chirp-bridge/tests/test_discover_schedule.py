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
