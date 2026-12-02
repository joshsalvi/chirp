"""Location-scoped cache clearing: one location's upload keeps the others' entries."""
from app.cache import TTLCache
from app.instance_registry import _current_instance_db_filename


def _with_scope(name, fn):
    tok = _current_instance_db_filename.set(name)
    try:
        return fn()
    finally:
        _current_instance_db_filename.reset(tok)


def test_clear_scope_keeps_other_locations():
    c = TTLCache(ttl_seconds=60, maxsize=16)
    _with_scope("a.db", lambda: c.set("life", 1))
    _with_scope("b.db", lambda: c.set("life", 2))
    _with_scope("a.db", c.clear_scope)
    assert _with_scope("a.db", lambda: c.get("life")) is None
    assert _with_scope("b.db", lambda: c.get("life")) == 2


def test_clear_scope_without_location_clears_all():
    c = TTLCache(ttl_seconds=60, maxsize=16)
    _with_scope("a.db", lambda: c.set("x", 1))
    c.set("x", 2)
    c.clear_scope()
    assert _with_scope("a.db", lambda: c.get("x")) is None and c.get("x") is None
