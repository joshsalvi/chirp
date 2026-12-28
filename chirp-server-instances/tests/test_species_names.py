"""Bird names in other languages (eBird taxonomy, cached per language)."""


def test_languages_and_names(client, monkeypatch, tmp_path):
    from app.config import settings
    from app.services import species_names as sn
    monkeypatch.setattr(settings, "data_dir", str(tmp_path))
    sn._mem.clear()
    calls = []

    class R:
        def __init__(self, rows): self.rows = rows
        def raise_for_status(self): pass
        def json(self): return self.rows
    tax = {"en": [{"speciesCode": "norcar", "comName": "Northern Cardinal"}, {"speciesCode": "eurrob1", "comName": "European Robin"}],
           "de": [{"speciesCode": "norcar", "comName": "Rotkardinal"}, {"speciesCode": "eurrob1", "comName": "Rotkehlchen"}]}
    monkeypatch.setattr(sn.httpx, "get", lambda url, params, headers, timeout: calls.append(params["locale"]) or R(tax[params["locale"]]))
    langs = client.get("/api/v1/species/languages").json()
    assert langs[0]["code"] == "" and langs[0]["name"] == "English" and len(langs) > 40
    hu = next(l for l in langs if l["code"] == "hu"); de = next(l for l in langs if l["code"] == "de")
    assert hu["full"] is False and hu["species"] < 2000 and de["full"] is True
    r = client.get("/api/v1/species/names", params={"locale": "de"})
    assert r.status_code == 200 and r.json()["names"] == {"Northern Cardinal": "Rotkardinal", "European Robin": "Rotkehlchen"}
    assert "max-age" in r.headers["cache-control"]
    sn._mem.clear()
    client.get("/api/v1/species/names", params={"locale": "de"})
    assert calls == ["en", "de"]                                   # second time from the cache file
    assert client.get("/api/v1/species/names", params={"locale": "xx"}).status_code == 400
    assert client.put("/api/v1/settings", json={"species_language": "de"}).json()["species_language"] == "de"
    # Back to English: "" clears it (None alone means "not sent")
    assert client.put("/api/v1/settings", json={"species_language": ""}).json()["species_language"] is None
    assert client.put("/api/v1/settings", json={"species_language": "xx"}).status_code == 422
