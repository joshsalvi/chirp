"""A bird page's count and its AI note use the same detections."""
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_note_and_header_agree(client):
    from app.api.birds import profile_to_out
    from app.database import SessionLocal
    from app.models import AppSettings, BirdProfile, Detection, Recording
    from app.services.profile_summary import _gather_species_data
    name = "Count Test Owl"
    with SessionLocal() as db:
        s = db.query(AppSettings).first()
        before = (s.min_confidence_display, s.show_deleted_detections)
        s.min_confidence_display, s.show_deleted_detections = 0.5, False
        p = BirdProfile(label=name, common_name=name)
        db.add(p)
        # kept, under the display confidence, from a Haikubox, deleted
        for i, (conf, extra) in enumerate([(0.9, {}), (0.2, {}), (0.8, {"haikubox_detection_id": "count-hb"}),
                                           (0.9, {"deleted_at": datetime(2026, 12, 2)})]):
            db.add(Recording(id=f"count-{i}", filename=f"count-{i}.wav", wav_path="", duration_seconds=3.0, trigger_timestamp=datetime(2026, 12, 1, i), **extra))
            db.flush()
            db.add(Detection(recording_id=f"count-{i}", label=name, common_name=name, confidence=conf))
        db.commit()
        try:
            data, out = _gather_species_data(db, p), profile_to_out(p, db)
            assert data["total_detections"] == 2
            assert 2 in out.model_dump().values()
        finally:
            db.query(Detection).filter(Detection.common_name == name).delete()
            db.query(Recording).filter(Recording.id.like("count-%")).delete()
            db.delete(p)
            s.min_confidence_display, s.show_deleted_detections = before
            db.commit()
