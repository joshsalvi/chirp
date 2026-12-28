"""Unsaved Live Detect clips (each one heard a bird) become normal
recordings instead of being deleted."""
from datetime import datetime, timedelta


def test_unsaved_clips_are_kept(client):
    from app.database import SessionLocal
    from app.models import Recording
    from app.services.live_detect_cleanup import cleanup_orphaned_live_detect_clips
    db = SessionLocal()
    old = Recording(filename="livedetect_old.wav", wav_path="/tmp/livedetect_old.wav", is_live_detect_clip=True, duration_seconds=3.0,
                    trigger_timestamp=datetime.utcnow() - timedelta(hours=2), processing_status="done")
    new = Recording(filename="livedetect_new.wav", wav_path="/tmp/livedetect_new.wav", is_live_detect_clip=True, duration_seconds=3.0,
                    trigger_timestamp=datetime.utcnow() - timedelta(minutes=5), processing_status="done")
    db.add_all([old, new]); db.commit()
    ids = (old.id, new.id)
    assert cleanup_orphaned_live_detect_clips(db) == 1
    db.expire_all()
    a, b = (db.get(Recording, i) for i in ids)
    assert a is not None and a.is_live_detect_clip is False      # kept as a normal recording
    assert b is not None and b.is_live_detect_clip is True       # session may still be running
    assert cleanup_orphaned_live_detect_clips(db) == 0           # nothing left to do
    for i in ids:                                                # shared test database
        db.delete(db.get(Recording, i))
    db.commit()
    db.close()
