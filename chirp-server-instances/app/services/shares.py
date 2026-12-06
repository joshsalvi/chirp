"""
Public share links for recordings.

Each share makes a new link with its own expiry, chosen when it's made
(30 days by default, or never). The link opens a public page at /s/<token>
(api/public_share.py) that anyone can play without an account; it stops
working at its expiry or when someone revokes it.

On a multi-site server the token starts with the first 8 characters of
its site's id ("ab12cd34-..."), so a visitor's request finds the site
without a second index to keep in step. A single-site server's tokens are
just the random part.
"""
import contextlib
from datetime import datetime, timedelta
from typing import Iterator, Optional, Tuple

DEFAULT_DAYS = 30
CHOICES = (1, 7, 30, 90, 365)     # offered in the app, plus "never"


from .site_links import new_token, open_site_db, utcnow as _utcnow


def expiry_for(days: Optional[int], now: Optional[datetime] = None) -> Optional[datetime]:
    """None or 0 days = never expires."""
    if not days:
        return None
    return (now or _utcnow()) + timedelta(days=int(days))


def create(db, recording_id: str, days: Optional[int], user: Optional[str] = None):
    from ..models import ShareToken
    row = ShareToken(token=new_token(), recording_id=recording_id, created_at=_utcnow(),
                     expires_at=expiry_for(days), created_by=user, view_count=0)
    db.add(row)
    db.commit()
    return row


def _site_allows(db) -> bool:
    """Settings → Shared Links → Allow share links (off stops every link)."""
    from ..models import AppSettings
    s = db.query(AppSettings).first()
    return s is None or s.public_shares_enabled is not False


def is_live(row, now: Optional[datetime] = None) -> bool:
    return row is not None and (row.expires_at is None or row.expires_at > (now or _utcnow()))


@contextlib.contextmanager
def open_share(token: str) -> Iterator[Tuple[object, object, object]]:
    """(db, share, recording) for a live link, or (None, None, None). The
    database session (and, on a multi-site server, the site context) stays
    open for the block."""
    from ..models import ShareToken, Recording
    with open_site_db(token) as db:
        share = db.query(ShareToken).filter(ShareToken.token == token).first() if db is not None else None
        rec = db.query(Recording).filter(Recording.id == share.recording_id).first() if share else None
        ok = (is_live(share) and rec is not None and getattr(rec, "deleted_at", None) is None
              and _site_allows(db))
        yield (db, share, rec) if ok else (None, None, None)


def to_out(row, title: Optional[str] = None) -> dict:
    return {
        "token": row.token,
        "url": f"/s/{row.token}",
        "recording_id": row.recording_id,
        "created_at": row.created_at.isoformat() + "Z" if row.created_at else None,
        "expires_at": row.expires_at.isoformat() + "Z" if row.expires_at else None,
        "created_by": row.created_by,
        "views": row.view_count or 0,
        "last_viewed_at": row.last_viewed_at.isoformat() + "Z" if getattr(row, "last_viewed_at", None) else None,
        "live": is_live(row),
        "title": title,
    }
