"""
Google Perch v2 on the server: Settings → Detection, off by default.

AppSettings.detection_model "perch2" makes Perch the server's detection
model (uploads, Re-analyze, Live Detect) in place of BirdNET v3. It shares
v3's minimum confidence setting, owl check and location filter.

Model: ONNX, 5 s of 32 kHz mono in, 14,795 raw scores out (about 10,300 are
birds). 413 MB, downloaded when chosen to ai_models_dir/perch2 and checked
against the repository's SHA256SUMS. Apache 2.0.

Names: data/perch2_labels_to_v24.tsv maps 6,471 Perch labels to the BirdNET
2.4 labels Chirp uses, so profiles and the life list don't split. The rest
have no location data here and are dropped, as with BirdNET v3.

Confidence: Perch's scores aren't probabilities. They're put on a 0-1 scale
where 0.5 is a raw score of 10, the 90% precision point on the evaluation
soundscapes (docs/model-evaluation-2026-10.md), like v3's default of 0.5.
There Perch found fewer birds than v3 and had the fewest false alarms on noise.
"""
import logging
import os
import threading
import time
from pathlib import Path
from typing import Optional

import numpy as np

from . import birdnet3 as _b3

logger = logging.getLogger("chirp.perch")

LABEL = "Perch v2"
REPO = "https://huggingface.co/tphakala/Perch-v2-Models/resolve/main"
FILES = {"model": "full/perch_v2_no_dft_fp32.onnx", "labels": "full/perch_v2_labels.txt"}
DEFAULT_MIN_CONF = 0.5
SCORE_MID, SCORE_SCALE = 10.0, 2.0
MAP_FILE = Path(__file__).parent / "data" / "perch2_labels_to_v24.tsv"

_lock = threading.Lock()
_state = {"state": "idle", "error": None, "bytes": 0, "total": 0}
_session = None
_index = None             # (indices into the output, BirdNET 2.4 labels)


def model_dir() -> Path:
    from ..config import settings
    return Path(settings.ai_models_dir) / "perch2"


def _path(key: str) -> Path:
    return model_dir() / os.path.basename(FILES[key])


def installed() -> bool:
    return all(_path(k).exists() for k in FILES)


def status() -> dict:
    return _b3.model_status(_state, installed(), _path("model"))


def ensure_downloaded() -> dict:
    """Start the download in the background if the model isn't here yet."""
    with _lock:
        if not installed() and _state["state"] != "downloading":
            _state.update(state="downloading", error=None, bytes=0, total=0)
            threading.Thread(target=_b3.fetch_model, args=(LABEL, REPO, FILES, model_dir(), _state),
                             name="perch-download", daemon=True).start()
    return status()


def _load():
    global _session, _index
    with _lock:
        if _session is not None:
            return
        # The file's first line names the label set; it isn't a label.
        labels = [l.strip() for l in _path("labels").read_text(encoding="utf-8").splitlines() if l.strip()][1:]
        index = _b3.label_index(labels, MAP_FILE)
        sess = _b3.onnx_session(_path("model"))
        n = next(o.shape[-1] for o in sess.get_outputs() if o.name == "label")
        if n != len(labels):
            raise RuntimeError(f"Perch label list ({len(labels)}) doesn't match the model ({n})")
        _index, _session = index, sess
        logger.info("Perch v2 loaded: %d of %d labels map to Chirp species", len(index[0]), len(labels))


def confidence(raw: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-(np.asarray(raw, dtype=np.float32) - SCORE_MID) / SCORE_SCALE))


def analyze(wav_path: str, *, lat: Optional[float] = None, lon: Optional[float] = None,
            when=None, min_conf: float = DEFAULT_MIN_CONF, start_utc=None,
            owls: bool = True, diag: Optional[dict] = None) -> list:
    """Detections in the same form as birdnet3.analyze."""
    if not installed():
        raise RuntimeError("Perch v2 model isn't downloaded yet")
    t0 = time.time()
    y = _b3._audio(wav_path)
    if len(y) < _b3.SR * 0.5:
        return []
    _load()
    starts, raw = _b3.window_scores(_session, _index[0], y, "label")
    out = _b3.to_detections(starts, confidence(raw), _index[1], len(y) / _b3.SR, lat, lon, when, min_conf)
    if owls:
        out = _b3.owl_check(out, wav_path, lat=lat, lon=lon, start_utc=start_utc, diag=diag)
    logger.info("Perch v2: %d detection(s) in %.1f s of audio (%.1f s)", len(out), len(y) / _b3.SR, time.time() - t0)
    return out
