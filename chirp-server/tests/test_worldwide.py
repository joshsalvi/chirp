"""Chirp anywhere: a location sets the site's time zone and, the first time, its units."""


def test_locale_for_places(client):
    r = client.get("/api/v1/settings/location/locale", params={"lat": -33.87, "lon": 151.2}).json()
    assert r == {"timezone": "Australia/Sydney", "country": "AU", "temperature_unit": "C", "distance_unit": "km"}
    assert client.get("/api/v1/settings/location/locale", params={"lat": 42.28, "lon": -71.35}).json()["temperature_unit"] == "F"
    assert client.get("/api/v1/settings/location/locale", params={"lat": 95, "lon": 0}).status_code == 400


def test_saving_a_location_sets_time_zone_and_units(client):
    from app.database import SessionLocal
    from app.models import AppSettings
    db = SessionLocal(); s = db.query(AppSettings).first()
    before = {k: getattr(s, k) for k in ("latitude", "longitude", "timezone", "temperature_unit", "distance_unit")}
    s.latitude = s.longitude = None; s.timezone = "America/New_York"; s.temperature_unit = "F"; s.distance_unit = "mi"
    db.commit(); db.close()
    try:
        out = client.put("/api/v1/settings", json={"latitude": 35.68, "longitude": 139.69}).json()
        assert out["timezone"] == "Asia/Tokyo" and out["temperature_unit"] == "C" and out["distance_unit"] == "km"
        # a later move changes the time zone but keeps chosen units
        client.put("/api/v1/settings", json={"temperature_unit": "F"})
        out = client.put("/api/v1/settings", json={"latitude": -1.29, "longitude": 36.82}).json()
        assert out["timezone"] == "Africa/Nairobi" and out["temperature_unit"] == "F"
        # a save that names a time zone keeps it
        out = client.put("/api/v1/settings", json={"latitude": 51.5, "longitude": -0.12, "timezone": "UTC"}).json()
        assert out["timezone"] == "UTC"
    finally:
        db = SessionLocal(); s = db.query(AppSettings).first()
        for k, v in before.items():
            setattr(s, k, v)
        db.commit(); db.close()


def test_daily_summary_weather_uses_site_units(monkeypatch):
    from app.services import daily_summary as ds
    seen = {}

    class R:
        def raise_for_status(self): pass
        def json(self): return {"current": {"temperature_2m": 21, "weather_code": 0, "wind_speed_10m": 12},
                                "daily": {"temperature_2m_max": [24], "temperature_2m_min": [15]}}
    monkeypatch.setattr(ds.httpx, "get", lambda url, params, timeout: seen.update(params) or R())
    w = ds._fetch_weather(48.85, 2.35, "metric", "C")
    assert seen["temperature_unit"] == "celsius" and seen["wind_speed_unit"] == "kmh" and w["t_unit"] == "°C" and w["w_unit"] == "km/h"
    ds._fetch_weather(42.28, -71.35, "imperial", "F")
    assert seen["temperature_unit"] == "fahrenheit" and seen["wind_speed_unit"] == "mph"
