"""Birds BirdNET 2.4 doesn't know: names, ranges, and no change to the rest."""
import datetime

import numpy as np
import pytest


def _map(path):
    return dict(l.split("\t", 1) for l in path.read_text(encoding="utf-8").splitlines()
                if "\t" in l and not l.startswith("#"))


def test_names_never_split_a_species():
    pytest.importorskip("birdnetlib")
    from app.services import birdnet3, more_species, perch
    from app.services.birdnet_pass import labels
    known, more = set(labels()), set(more_species.species())
    assert 3500 < len(more) < 4000 and not known & more
    assert not {x.split("_", 1)[1].lower() for x in known} & {x.split("_", 1)[1].lower() for x in more}
    v3, p = _map(birdnet3.MAP_FILE), _map(perch.MAP_FILE)
    for m in (v3, p):
        assert all(v in known or v in more for v in m.values())
    # Renamed or split since 2.4: they stay the bird people already have.
    for label, name in {"Setophaga aestiva_American Yellow Warbler": "Setophaga petechia_Yellow Warbler",
                        "Larus smithsonianus_American Herring Gull": "Larus argentatus_Herring Gull",
                        "Numenius hudsonicus_Hudsonian Whimbrel": "Numenius phaeopus_Whimbrel",
                        "Ardea coromanda_Eastern Cattle Egret": "Bubulcus ibis_Cattle Egret"}.items():
        assert v3[label] == name
    assert v3["Falco cenchroides_Nankeen Kestrel"] == "Falco cenchroides_Nankeen Kestrel"
    assert p["Larus smithsonianus"] == "Larus argentatus_Herring Gull"


def test_reported_only_where_they_occur(monkeypatch):
    from app.services import birdnet3, birdnet_pass, more_species
    day = datetime.date(2026, 12, 29)
    kestrel, jay = "Falco cenchroides_Nankeen Kestrel", "Cyanocitta cristata_Blue Jay"
    S = np.array([[0.9, 0.8]], dtype=np.float32)
    names = lambda lat, lon: {d["label"] for d in birdnet3.to_detections([0.0], S, [kestrel, jay], 5.0, lat, lon, day, 0.5)}
    monkeypatch.setattr(birdnet_pass, "allowed_labels", lambda *a: {jay})
    monkeypatch.setattr(more_species, "expected", lambda *a: frozenset())
    assert names(42.28, -71.35) == {jay}
    monkeypatch.setattr(more_species, "expected", lambda *a: frozenset({kestrel}))
    assert names(-33.8, 151.2) == {kestrel, jay}


def test_no_location_or_no_ranges_means_not_reported(monkeypatch):
    from app.services import more_species
    asked = []
    monkeypatch.setattr(more_species, "installed", lambda: False)
    monkeypatch.setattr(more_species, "ensure_downloaded", lambda: asked.append(1))
    monkeypatch.setattr(more_species, "_expected", {})
    day = datetime.date(2026, 12, 29)
    assert more_species.expected(None, None, day) == frozenset() and not asked
    assert more_species.expected(-33.8, 151.2, day) == frozenset() and asked
    assert not more_species._expected          # looked up again once the ranges are here


def test_split_species_make_one_detection(monkeypatch):
    from app.services import birdnet3, more_species
    monkeypatch.setattr(more_species, "expected", lambda *a: frozenset())
    y = "Setophaga petechia_Yellow Warbler"
    out = birdnet3.to_detections([0.0], np.array([[0.6, 0.9]]), [y, y], 5.0, None, None, None, 0.5)
    assert len(out) == 1 and out[0]["confidence"] == 0.9
