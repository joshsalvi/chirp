"""The spectrogram drawn after an upload or re-analysis is the one the app
asks for, and re-analysis leaves no image with the old detection boxes."""
import datetime
import os
import uuid

import numpy as np
import pytest
import soundfile as sf


@pytest.fixture
def rec35(client):
    """A recording on a site that shows detections from 35 %."""
    from app.config import settings
    from app.database import SessionLocal
    from app.models import AppSettings, Detection, Recording
    db = SessionLocal()
    s = db.query(AppSettings).filter(AppSettings.id == 1).first()
    before, s.min_confidence_display = s.min_confidence_display, 0.35
    rid = "view-" + uuid.uuid4().hex[:8]
    wav = os.path.join(settings.recordings_dir, rid + ".wav")
    os.makedirs(settings.recordings_dir, exist_ok=True)
    sf.write(wav, 0.1 * np.sin(np.arange(12 * 48000) / 4), 48000, subtype="PCM_16")
    db.add(Recording(id=rid, filename=rid + ".wav", wav_path=wav, trigger_timestamp=datetime.datetime(2026, 6, 1, 6),
                     duration_seconds=12, sample_rate=48000, channels=1, processing_status="done"))
    db.add(Detection(recording_id=rid, common_name="Blue Jay", label="x_Blue Jay", confidence=0.8,
                     start_time=0, end_time=3, source="device"))
    db.commit()
    yield db, rid
    db.query(Detection).filter(Detection.recording_id == rid).delete()
    db.query(Recording).filter(Recording.id == rid).delete()
    db.query(AppSettings).filter(AppSettings.id == 1).first().min_confidence_display = before
    db.commit(); db.close()


def _load(db, rid):
    from app.models import AppSettings, Recording
    db.expire_all()
    return (db.query(Recording).filter(Recording.id == rid).first(),
            db.query(AppSettings).filter(AppSettings.id == 1).first())


def test_drawn_image_is_the_one_served(client, rec35, monkeypatch):
    from app.api import recordings as r
    db, rid = rec35
    rec, s = _load(db, rid)
    for thumb in (False, True):
        r.draw_view_spectrogram(rec, s, thumb)
        assert os.path.exists(os.path.join(r.settings.spectrograms_dir,
                                           f"{rid}_spectrogram_35{'_thumb2' if thumb else ''}.png"))

    def no_drawing(*a, **k):
        raise AssertionError("drawn again on request")
    monkeypatch.setattr(r.processor, "generate_spectrogram", no_drawing)
    for q in ("", "?thumb=true"):
        assert client.get(f"/api/v1/recordings/{rid}/spectrogram{q}").status_code == 200


def test_owl_recordings_use_the_low_view(client, rec35):
    from app.api import recordings as r
    from app.models import Detection
    db, rid = rec35
    db.add(Detection(recording_id=rid, common_name="Barred Owl", label="x_Barred Owl", confidence=0.9,
                     start_time=3, end_time=6, source="device"))
    db.commit()
    rec, s = _load(db, rid)
    assert r.draw_view_spectrogram(rec, s).endswith("_spectrogram_35_low.png")


def test_old_boxes_are_dropped(client, rec35):
    from app.api import recordings as r
    from app.services.audio_processor import DSP_VERSION
    db, rid = rec35
    rec, s = _load(db, rid)
    base = r.settings.spectrograms_dir
    os.makedirs(base, exist_ok=True)
    names = [f"{rid}_spectrogram_{k}.png" for k in
             ("0", "35", "35_low", "50_thumb2", "35_pal-pastel", f"enhanced_{DSP_VERSION}",
              f"enhanced_{DSP_VERSION}_low", f"rumbleremoved_{DSP_VERSION}")]
    other = os.path.join(base, "someone-else_spectrogram_35.png")
    for n in names + [os.path.basename(other)]:
        open(os.path.join(base, n), "wb").close()
    r._drop_drawn_spectrograms(rec)
    assert not [n for n in names if os.path.exists(os.path.join(base, n))]
    assert os.path.exists(other)
    os.remove(other)


def test_image_still_offered_after_cleanup(client, rec35):
    from app.api import recordings as r
    db, rid = rec35
    rec, s = _load(db, rid)
    rec.spectrogram_path = r.draw_view_spectrogram(rec, s)
    db.commit()
    os.remove(rec.spectrogram_path)
    assert client.get(f"/api/v1/recordings/{rid}").json()["spectrogram_url"]
    assert client.get(f"/api/v1/recordings/{rid}/spectrogram").status_code == 200


def test_threshold_change_draws_the_new_view(client, rec35):
    from app.api.app_settings import _regenerate_spectrograms_bg
    from app.config import settings
    db, rid = rec35
    _, s = _load(db, rid)
    s.min_confidence_display = 0.45
    db.commit()
    _regenerate_spectrograms_bg(0.45)
    rec, _ = _load(db, rid)
    assert rec.spectrogram_path == os.path.join(settings.spectrograms_dir, f"{rid}_spectrogram_45.png")
    assert os.path.exists(rec.spectrogram_path)
