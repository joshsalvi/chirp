"""
Birds BirdNET 2.4 has no name or range for: about 3,700 species, mostly in
Africa, Asia, Australia, the Pacific and South America, that BirdNET v3 and
Perch v2 can hear.

data/more_species.tsv lists them by Chirp name. Where they occur comes from
the BirdNET Geomodel 3.0.4 (15.5 MB ONNX, Apache 2.0; latitude, longitude
and week in, a score for each of 14,082 species out), downloaded once to
ai_models_dir/geomodel and checked against the repository's SHA256SUMS.

Species BirdNET 2.4 knows keep the location list they've always had
(birdnet_pass.allowed_labels), so this only ever adds birds. Without a site
location, or until the model is here, these species aren't reported.
"""
import logging
import threading
from pathlib import Path

import numpy as np

from . import birdnet3 as _b3

logger = logging.getLogger("chirp.more_species")

REPO = "https://huggingface.co/tphakala/BirdNET-Geomodel/resolve/main"
FILES = {"model": "birdnet-geomodel-v3.0.4-fp32-b1.onnx", "labels": "birdnet-geomodel-v3.0.4-labels-b1.txt"}
LIST_FILE = Path(__file__).parent / "data" / "more_species.tsv"
# The geomodel's guide puts 0.1 at about 0.3% of an area's eBird checklists,
# and its scores run low where few people birdwatch, so a little under that.
MIN_OCCURRENCE = 0.05

_lock = threading.Lock()
_state = {"state": "idle", "error": None, "bytes": 0, "total": 0}
_species = None           # Chirp name -> geomodel scientific name
_session = None
_index = None             # (Chirp names, indices into the geomodel's output)
_expected = {}            # (lat, lon, week) -> frozenset of Chirp names


def species() -> dict:
    global _species
    if _species is None:
        _species = dict(l.split("\t", 1) for l in LIST_FILE.read_text(encoding="utf-8").splitlines()
                        if "\t" in l and not l.startswith("#"))
    return _species


def model_dir() -> Path:
    from ..config import settings
    return Path(settings.ai_models_dir) / "geomodel"


def installed() -> bool:
    return all((model_dir() / f).exists() for f in FILES.values())


def status() -> dict:
    return {**_b3.model_status(_state, installed(), model_dir() / FILES["model"]), "species": len(species())}


def ensure_downloaded() -> dict:
    with _lock:
        if not installed() and _state["state"] != "downloading":
            _state.update(state="downloading", error=None, bytes=0, total=0)
            threading.Thread(target=_b3.fetch_model, args=("BirdNET Geomodel", REPO, FILES, model_dir(), _state),
                             name="geomodel-download", daemon=True).start()
    return status()


def _load():
    global _session, _index
    if _session is not None:
        return
    rows = [l for l in (model_dir() / FILES["labels"]).read_text(encoding="utf-8").splitlines() if l.strip()]
    at = {l.split("_", 1)[0]: i for i, l in enumerate(rows)}
    names = [n for n, sci in species().items() if sci in at]
    sess = _b3.onnx_session(model_dir() / FILES["model"])
    _index = (names, np.array([at[species()[n]] for n in names]))
    _session = sess
    logger.info("BirdNET Geomodel loaded: ranges for %d more species", len(names))


def expected(lat, lon, when) -> frozenset:
    """Names from the list that occur at lat/lon in when's week. Empty when
    that can't be told: these birds are never reported on a guess."""
    if lat is None or lon is None or when is None:
        return frozenset()
    from .birdnet_pass import _week_48
    key = (round(float(lat), 2), round(float(lon), 2), _week_48(when))
    if key in _expected:
        return _expected[key]
    if not installed():
        ensure_downloaded()
        return frozenset()
    try:
        with _lock:
            _load()
        x = np.array([key], dtype=np.float32)
        p = _session.run(None, {_session.get_inputs()[0].name: x})[0][0]
        names, idx = _index
        found = frozenset(n for n, v in zip(names, p[idx]) if v >= MIN_OCCURRENCE)
    except Exception as e:
        logger.warning("Ranges for more species unavailable: %s", e)
        return frozenset()
    if len(_expected) > 2000:
        _expected.clear()
    _expected[key] = found
    return found
