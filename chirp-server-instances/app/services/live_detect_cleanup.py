"""
Live Detect clips that were never saved into a session.

Live Detect stores a short clip only when it hears a bird (live_detect.py
deletes clips with nothing in them straight away). Saving a session merges
its clips into one recording. People often just lock the phone or close the
page instead, so clips nobody saved become normal recordings after an hour
without activity: the Save prompt promises the detections stay in history
either way. Save still works afterwards; it finds the clips by id.

Until Dec 2026 these clips were deleted after 24 hours, which threw away
real detections.
"""
import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

# Long enough that a session still running keeps its clips together;
# short enough that birds show up in Recordings the same day.
KEEP_AFTER_MINUTES = 60


def cleanup_orphaned_live_detect_clips(db, recordings_dir: str = "", spectrograms_dir: str = "", clips_dir: str = "") -> int:
    """Turns unsaved Live Detect clips older than KEEP_AFTER_MINUTES into
    normal recordings. Returns how many. Safe to call repeatedly."""
    from ..models import Recording
    cutoff = datetime.utcnow() - timedelta(minutes=KEEP_AFTER_MINUTES)
    n = (db.query(Recording)
         .filter(Recording.is_live_detect_clip.is_(True), Recording.trigger_timestamp < cutoff)
         .update({Recording.is_live_detect_clip: False}, synchronize_session=False))
    db.commit()
    if n:
        logger.info("Kept %d unsaved Live Detect clip(s) as recordings", n)
    return n
