"""
Bird watch alerts (services/bird_watch.py)
===========================================

People tag species in Settings → My Notifications (or on a species page):
  every  a push each time the species is in a new recording, linking to it
         (at most one per species per person every 10 minutes)
  daily  one summary at 7 pm local time with today's counts, opening
         the Watched birds page (/watched)
  both   both of the above
  off    stays on the list, no pushes (removing it is separate)
"""

# Watch modes. "both": a push each time plus the 7 pm summary. "off": kept
# on the person's list but silent (removing it is a separate action).
WATCH_MODES = ("every", "daily", "both", "off")
EVERY_MODES = ("every", "both")
DAILY_MODES = ("daily", "both")

import logging
from datetime import datetime, timedelta

logger = logging.getLogger("chirp.bird_watch")
COOLDOWN = timedelta(minutes=10)


def _display_threshold(db) -> float:
    from ..models import AppSettings
    s = db.query(AppSettings).filter(AppSettings.id == 1).first()
    return float(getattr(s, "min_confidence_display", 0) or 0) if s else 0.0


def notify_watchers(db, rec_id: str) -> int:
    """Push "every" watchers for the species shown on this recording."""
    from ..models import BirdWatch, Recording
    from .push_notifications import send_push_to_all
    rec = db.query(Recording).filter(Recording.id == rec_id).first()
    if not rec or getattr(rec, "deleted_at", None) or getattr(rec, "is_live_detect_clip", False) \
            or getattr(rec, "is_live_session", False) or getattr(rec, "is_bat", False):
        return 0
    floor = _display_threshold(db)
    best = {}
    for d in rec.detections or []:
        if d.common_name and (d.confidence or 0) >= floor:
            k = d.common_name.lower()
            best[k] = max(best.get(k, (0, d.common_name))[0], d.confidence or 0), d.common_name
    if not best:
        return 0
    now = datetime.utcnow()
    sent = 0
    for w in db.query(BirdWatch).filter(BirdWatch.mode.in_(EVERY_MODES)).all():
        hit = best.get((w.common_name or "").lower())
        if not hit or (w.last_notified_at and now - w.last_notified_at < COOLDOWN):
            continue
        conf, name = hit
        uid = w.user_id
        send_push_to_all(db, f"{name} detected", f"{round(conf * 100)}% confidence. Tap to listen.",
                         url=f"/recordings/{rec.id}", tag="bird-watch",
                         user_filter=(lambda u, uid=uid: u.id == uid) if uid else None)
        w.last_notified_at = now
        db.commit()
        sent += 1
    return sent


def watched_day(db, names, day_start_utc: datetime, day_end_utc: datetime, tz=None) -> list:
    """One day of the given watched species, for the 7 pm push and the
    Watched birds page so both show the same numbers. Per species heard:
    recordings, detections, best confidence and its recording, first and
    last time heard (site-local when tz is given). Sorted by recordings."""
    from datetime import timezone as _tz
    from sqlalchemy import func
    from sqlalchemy.orm import selectinload
    from ..models import Detection, Recording
    want = {n.lower(): n for n in names if n}
    if not want:
        return []
    floor = _display_threshold(db)
    recs = (db.query(Recording).options(selectinload(Recording.detections))
            .join(Detection, Detection.recording_id == Recording.id)
            .filter(func.lower(Detection.common_name).in_(list(want)),
                    Detection.confidence >= floor,
                    Recording.trigger_timestamp >= day_start_utc,
                    Recording.trigger_timestamp < day_end_utc,
                    Recording.deleted_at.is_(None))
            .distinct().all())
    per = {}
    for r in recs:
        for d in r.detections or []:
            k = (d.common_name or "").lower()
            if k not in want or float(d.confidence or 0) < floor:
                continue
            e = per.setdefault(k, {"name": d.common_name, "recs": set(), "detections": 0,
                                   "best": 0.0, "best_recording_id": None, "first": None, "last": None,
                                   "scientific": None})
            e["recs"].add(r.id)
            e["detections"] += 1
            e["scientific"] = e["scientific"] or d.scientific_name
            if float(d.confidence or 0) >= e["best"]:
                e["best"], e["best_recording_id"] = float(d.confidence or 0), r.id
            t = r.trigger_timestamp
            if t is not None:
                e["first"] = t if e["first"] is None or t < e["first"] else e["first"]
                e["last"] = t if e["last"] is None or t > e["last"] else e["last"]

    def local(t):
        if t is None:
            return None
        if tz is not None:
            t = t.replace(tzinfo=_tz.utc).astimezone(tz)
        return t.strftime("%-I:%M %p")

    out = [{"name": e["name"], "scientific": e["scientific"], "recordings": len(e["recs"]),
            "detections": e["detections"], "best": round(e["best"], 2),
            "best_recording_id": e["best_recording_id"],
            "first_heard": local(e["first"]), "last_heard": local(e["last"])}
           for e in per.values()]
    out.sort(key=lambda x: (-x["recordings"], x["name"].lower()))
    return out


def send_daily_watch_summaries(db, day_start_utc: datetime, day_end_utc: datetime, day=None) -> int:
    """One push per person with "daily" watches: today's counts. Opens the
    Watched birds page for that day (day: the site-local date)."""
    from ..models import BirdWatch
    from .push_notifications import send_push_to_all
    by_user = {}
    for w in db.query(BirdWatch).filter(BirdWatch.mode.in_(DAILY_MODES)).all():
        by_user.setdefault(w.user_id, []).append(w.common_name)
    url = f"/watched?date={day.isoformat()}" if day else "/watched"
    sent = 0
    for uid, names in by_user.items():
        rows = watched_day(db, names, day_start_utc, day_end_utc)
        if rows:
            body = " · ".join(f"{r['name']} ×{r['recordings']}" for r in rows[:6])
            if len(rows) > 6:
                body += f" · +{len(rows) - 6} more"
        else:
            body = "None of your watched birds were heard today."
        send_push_to_all(db, "Your watched birds today", body, url=url,
                         tag="bird-watch-daily", data={"date": day.isoformat()} if day else None,
                         user_filter=(lambda u, uid=uid: u.id == uid) if uid else None)
        sent += 1
    return sent
