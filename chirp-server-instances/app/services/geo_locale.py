"""Where in the world a site is: time zone from its coordinates, country from
the time zone, and default units from the country. Offline (tzfpy, pytz)."""
from typing import Optional

IMPERIAL = {"US", "LR", "MM"}          # °F, mph, inches; everyone else metric
DEFAULT_TZ = "America/New_York"         # the old column default; treated as "never chosen"


def tz_for(lat: Optional[float], lon: Optional[float]) -> Optional[str]:
    if lat is None or lon is None:
        return None
    try:
        import tzfpy
        tz = tzfpy.get_tz(float(lon), float(lat))
    except Exception:  # noqa: BLE001
        return None
    return tz if tz and not tz.startswith("Etc/") else None   # open ocean: no useful zone


def country_for_tz(tz: Optional[str]) -> Optional[str]:
    if not tz:
        return None
    try:
        import pytz
        for cc, zones in pytz.country_timezones.items():
            if tz in zones:
                return cc.upper()
    except Exception:  # noqa: BLE001
        pass
    return None


def units_for(s) -> str:
    """'metric' or 'imperial' for wind and distance, from the site's distance unit."""
    return "imperial" if (getattr(s, "distance_unit", None) or "mi") == "mi" else "metric"
