"""
Public links that must find their site with no sign-in: share pages
(services/shares.py) and station setup codes (services/station_setup.py).

On a multi-site server a link's token starts with the first 8 hex
characters of its site's id ("ab12cd34-..."), so the request opens that
site's database directly. A single-site server's tokens are just the
random part and use the main database.
"""
import contextlib
import secrets
from datetime import datetime, timezone
from typing import Iterator, Optional


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _multi_site():
    try:
        from .. import instance_registry as reg
        from ..instance_registry import _current_instance_db_filename
        return reg, _current_instance_db_filename
    except ImportError:
        return None, None


def current_site_prefix() -> Optional[str]:
    reg, current = _multi_site()
    if not reg:
        return None
    filename = current.get()
    if not filename:
        return None
    from ..registry_db import RegistrySessionLocal
    from ..registry_models import Instance
    with RegistrySessionLocal() as r:
        inst = r.query(Instance).filter(Instance.db_filename == filename).first()
        return str(inst.id).replace("-", "")[:8] if inst else None


def new_token(nbytes: int = 16) -> str:
    """A random token, prefixed with the current site on a multi-site server."""
    prefix = current_site_prefix()
    token = secrets.token_urlsafe(nbytes)
    return f"{prefix}-{token}" if prefix else token


@contextlib.contextmanager
def open_site_db(token: str) -> Iterator[object]:
    """A database session for the site a token belongs to, or None. On a
    multi-site server the site context is set for the block too."""
    if not token or len(token) > 80:
        yield None
        return
    reg, current = _multi_site()
    prefix, _, rest = token.partition("-")
    if reg and rest and len(prefix) == 8 and all(c in "0123456789abcdef" for c in prefix):
        from sqlalchemy.orm import sessionmaker
        from ..registry_db import RegistrySessionLocal
        from ..registry_models import Instance
        try:
            with RegistrySessionLocal() as r:
                matches = [i.db_filename for i in r.query(Instance).all()
                           if str(i.id).replace("-", "").startswith(prefix)]
        except Exception:
            matches = []
        if matches:
            # 8 hex characters: a collision between sites is about 1 in 4 billion
            # per pair, so take the first.
            fname = matches[0]
            db = sessionmaker(bind=reg.get_engine_for_instance(fname))()
            ctx = current.set(fname)
            try:
                yield db
            finally:
                db.close()
                current.reset(ctx)
            return
    from ..database import SessionLocal
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
