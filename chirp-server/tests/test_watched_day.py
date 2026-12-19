"""0.5.19.bj: the watched-birds push opens /watched, a summary of that day."""
import sys
import types
import uuid
from datetime import date, datetime, timedelta

try:
    import pywebpush  # noqa: F401
except ImportError:
    _m = types.ModuleType("pywebpush"); _m.webpush = lambda *a, **k: None
    class WebPushException(Exception):
        pass
    _m.WebPushException = WebPushException; sys.modules["pywebpush"] = _m


def _db():
    from app.database import SessionLocal
    return SessionLocal()


def _admin(client):
    if client.get("/api/v1/notifications/prefs").status_code == 404:
        from app.api.auth import _get_crypt
        from app.models import User
        db = _db(); db.add(User(id=str(uuid.uuid4()), username="admin", hashed_pw=_get_crypt().hash("x"), role="admin", active=True)); db.commit(); db.close()


def test_watched_day_push_and_page(client, monkeypatch):
    from app.models import AppSettings, BirdWatch, Detection, Recording, User
    from app.services import bird_watch, push_notifications
    _admin(client)
    sent = []
    monkeypatch.setattr(push_notifications, "send_push_to_all",
                        lambda db, t, b, **k: sent.append((t, b, k["url"], k.get("data"))) or 1)
    db = _db()
    rids = [str(uuid.uuid4()) for _ in range(3)]
    try:
        s = db.query(AppSettings).filter(AppSettings.id == 1).first()
        s.timezone = "UTC"; s.min_confidence_display = 0.5
        uid = db.query(User).filter(User.username == "admin").first().id
        now = datetime.utcnow().replace(hour=12, minute=0, second=0, microsecond=0)
        for i, rid in enumerate(rids):
            db.add(Recording(id=rid, filename=f"{i}.wav", wav_path=f"/tmp/{i}.wav", duration_seconds=3.0,
                             trigger_timestamp=now + timedelta(hours=i - 2), processing_status="done"))
        dets = [(rids[0], "Zz Jay", 0.81), (rids[0], "Zz Jay", 0.6), (rids[1], "Zz Jay", 0.92),
                (rids[1], "Zz Wren", 0.7), (rids[2], "Zz Wren", 0.3)]   # last is below the floor
        for rid, name, c in dets:
            db.add(Detection(id=str(uuid.uuid4()), recording_id=rid, label=name, common_name=name, confidence=c))
        for n in ("Zz Jay", "Zz Wren", "Zz Owl"):
            db.add(BirdWatch(user_id=uid, common_name=n, mode="daily"))
        db.commit()
        day = now.date()
        start = datetime.combine(day, datetime.min.time())
        assert bird_watch.send_daily_watch_summaries(db, start, start + timedelta(days=1), day=day) == 1
        t, body, url, data = sent[0]
        assert url == f"/watched?date={day.isoformat()}" and data == {"date": day.isoformat()}
        assert body == "Zz Jay ×2 · Zz Wren ×1"

        r = client.get(f"/api/v1/notifications/watches/day?date={day.isoformat()}").json()
        assert (r["watched"], r["heard"], r["recordings"]) == (3, 2, 3)
        jay, wren, owl = r["species"]
        assert jay["name"] == "Zz Jay" and jay["recordings"] == 2 and jay["detections"] == 3
        assert jay["best"] == 0.92 and jay["best_recording_id"] == rids[1]
        assert jay["first_heard"] == "10:00 AM" and jay["last_heard"] == "11:00 AM"
        assert wren["recordings"] == 1 and wren["mode"] == "daily"
        assert owl == {**owl, "name": "Zz Owl", "recordings": 0}
        assert client.get("/api/v1/notifications/watches/day?date=nope").status_code == 400
        other = client.get(f"/api/v1/notifications/watches/day?date={(day - timedelta(days=3)).isoformat()}").json()
        assert other["heard"] == 0 and len(other["species"]) == 3
    finally:
        db.query(BirdWatch).filter(BirdWatch.common_name.in_(["Zz Jay", "Zz Wren", "Zz Owl"])).delete(synchronize_session=False)
        db.query(Detection).filter(Detection.recording_id.in_(rids)).delete(synchronize_session=False)
        db.query(Recording).filter(Recording.id.in_(rids)).delete(synchronize_session=False)
        db.commit(); db.close()
