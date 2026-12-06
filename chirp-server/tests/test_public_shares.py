"""Share links: made with an expiry (30 days by default, or never), opened
at /s/<token> by anyone, stopped by the person who made them or an admin."""
import datetime


def _settings(**kw):
    from app.database import SessionLocal
    from app.models import AppSettings
    db = SessionLocal()
    s = db.query(AppSettings).first()
    for k, v in kw.items():
        setattr(s, k, v)
    db.commit(); db.close()


def test_default_is_30_days(client):
    r = client.post("/api/v1/recordings/rec-a/share", json={"default": True})
    assert r.status_code == 200, r.text
    s = r.json()
    assert s["url"] == f"/s/{s['token']}"
    left = datetime.datetime.fromisoformat(s["expires_at"].replace("Z", "")) - datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    assert 29 <= left.days <= 30


def test_never_expires_and_custom(client):
    s = client.post("/api/v1/recordings/rec-a/share", json={"days": None}).json()
    assert s["expires_at"] is None
    s7 = client.post("/api/v1/recordings/rec-a/share", json={"days": 7}).json()
    assert s7["expires_at"] is not None
    assert client.post("/api/v1/recordings/rec-a/share", json={"days": 5000}).status_code == 422
    listed = client.get("/api/v1/recordings/rec-a/shares").json()
    assert listed["default_days"] == 30 and listed["enabled"] is True
    assert {s["token"], s7["token"]} <= {x["token"] for x in listed["shares"]}


def test_public_page_audio_and_views(client):
    tok = client.post("/api/v1/recordings/rec-a/share", json={"days": 1}).json()["token"]
    page = client.get(f"/s/{tok}")
    assert page.status_code == 200 and "Blue Jay" in page.text
    assert "noindex" in page.text and "42.28" not in page.text      # never shows location
    assert client.get(f"/s/{tok}/audio").status_code in (200, 206)
    assert 'data-at="0.00" data-to="3.00"' in page.text and "0:00.0<br>–0:03.0" in page.text   # detection link, start–stop
    wf = client.get(f"/s/{tok}/waveform")
    assert wf.status_code == 200 and len(wf.json()["waveform"]) > 10
    views = [x for x in client.get("/api/v1/recordings/rec-a/shares").json()["shares"] if x["token"] == tok][0]["views"]
    assert views >= 1


def test_each_bird_one_link_per_stretch(client):
    """Overlapping windows of one bird join; different birds stay apart."""
    from app.database import SessionLocal
    from app.models import Detection
    db = SessionLocal()
    db.add(Detection(id="ov-1", recording_id="rec-a", common_name="Tufted Titmouse", label="Baeolophus bicolor_Tufted Titmouse",
                     confidence=0.7, start_time=2, end_time=5, source="device"))
    db.add(Detection(id="ov-2", recording_id="rec-a", common_name="Carolina Wren", label="Thryothorus ludovicianus_Carolina Wren",
                     confidence=0.8, start_time=7, end_time=9, source="device"))
    db.add(Detection(id="ov-3", recording_id="rec-a", common_name="Tufted Titmouse", label="Baeolophus bicolor_Tufted Titmouse",
                     confidence=0.6, start_time=4, end_time=5, source="device"))
    db.commit(); db.close()
    try:
        tok = client.post("/api/v1/recordings/rec-a/share", json={"days": 1}).json()["token"]
        page = client.get(f"/s/{tok}").text
        assert 'data-at="0.00" data-to="3.00"' in page        # Blue Jay
        assert 'data-at="2.00" data-to="5.00"' in page        # Titmouse: overlaps, but its own link
        assert 'data-at="7.00" data-to="9.00"' in page
        assert page.count("data-to=") == 3
    finally:
        db = SessionLocal()
        db.query(Detection).filter(Detection.id.in_(["ov-1", "ov-2", "ov-3"])).delete(synchronize_session=False)
        db.commit(); db.close()


def test_expired_and_revoked_are_gone(client):
    from app.database import SessionLocal
    from app.models import ShareToken
    tok = client.post("/api/v1/recordings/rec-a/share", json={"days": 1}).json()["token"]
    db = SessionLocal()
    db.query(ShareToken).filter(ShareToken.token == tok).first().expires_at = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) - datetime.timedelta(minutes=1)
    db.commit(); db.close()
    assert client.get(f"/s/{tok}").status_code == 410
    assert client.get(f"/s/{tok}/audio").status_code in (404, 410)
    tok2 = client.post("/api/v1/recordings/rec-a/share", json={"days": 1}).json()["token"]
    assert client.delete(f"/api/v1/shares/{tok2}").status_code == 200
    assert client.get(f"/s/{tok2}").status_code == 410
    assert client.get("/s/nope-nothing").status_code == 410


def test_site_switch_and_default(client):
    tok = client.post("/api/v1/recordings/rec-a/share", json={"days": 1}).json()["token"]
    _settings(public_shares_enabled=False)
    try:
        assert client.post("/api/v1/recordings/rec-a/share", json={"days": 1}).status_code == 403
        assert client.get(f"/s/{tok}").status_code == 410
    finally:
        _settings(public_shares_enabled=True)
    assert client.get(f"/s/{tok}").status_code == 200
    assert client.put("/api/v1/settings", json={"share_default_days": 0}).status_code == 200
    try:
        assert client.post("/api/v1/recordings/rec-a/share", json={"default": True}).json()["expires_at"] is None
    finally:
        client.put("/api/v1/settings", json={"share_default_days": 30})


def test_old_share_api_gone(client):
    assert client.get("/api/v1/recordings/shared/abc").status_code in (401, 404, 405)

