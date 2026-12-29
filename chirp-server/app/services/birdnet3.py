"""
BirdNET v3 (developer preview 3.1) on the server: Settings → Detection.

AppSettings:
  detection_model      "birdnet3" (default): BirdNET v3 makes the server's
                       detections (uploads, Re-analyze, Live Detect), with
                       owl_check below in place of BirdNET 2.4's owl rules;
                       exp_birdnet3_min_conf is the threshold. "birdnet24":
                       BirdNET 2.4 with its owl rules (birdnet_pass.py).
                       "perch2": Google Perch v2 (perch.py).
  exp_birdnet3_shadow  with 2.4 only: BirdNET v3 also scores each recording
                       for comparison (shadow_detections, shown on the
                       recording page); nothing else changes.
  exp_birdnet3_main    from 0.5.13; no longer read.

Model: ONNX, 5 s of 32 kHz mono in, 11,560 scores out (birds, frogs,
insects, mammals). Downloaded on first use to ai_models_dir/birdnet3 and
checked against the repository's SHA256SUMS. CC BY-SA 4.0; the model's
terms bar poaching and military use (TERMS_OF_USE.txt is saved with it).

Names (data/birdnet3_labels_to_v24.tsv): a species BirdNET 2.4 knows keeps
the label Chirp already uses, renamed and split species included ("Grey
Catbird" is "Gray Catbird", "American Yellow Warbler" is "Yellow Warbler"),
so profiles and the life list don't split. About 3,000 other birds use their
eBird names (more_species.py). The remaining labels, mostly insects, frogs
and mammals, are dropped.

Location: the same list as the BirdNET 2.4 pass (birdnet_pass.allowed_labels,
including its night-caller allowance) for species 2.4 knows, and the BirdNET
Geomodel for the others.

Evaluation (docs/model-evaluation-2026-10.md): on 9.3 h of labeled
soundscapes it found about twice as many species as BirdNET 2.4 at the
same precision, with far fewer false alarms on noise.
"""
import hashlib
import logging
import os
import threading
import time
import urllib.request
from pathlib import Path
from typing import Optional

import numpy as np

logger = logging.getLogger("chirp.birdnet3")

LABEL = "BirdNET v3"

REPO = "https://huggingface.co/tphakala/BirdNET-v3.0-Models/resolve/main"
FILES = {
    "model": "full/birdnet-v3.0-preview3.1-fp32-b1.onnx",
    "labels": "full/birdnet-v3.0-preview3.1-labels-b1.txt",
    "terms": "TERMS_OF_USE.txt",
}
SR = 32000
WINDOW = 5.0
HOP = 2.5                 # half-window overlap: a call on a boundary is whole in the next window
DEFAULT_MIN_CONF = 0.5    # ~90% precision on the evaluation soundscapes
MAP_FILE = Path(__file__).parent / "data" / "birdnet3_labels_to_v24.tsv"

_lock = threading.Lock()
_state = {"state": "idle", "error": None, "bytes": 0, "total": 0}
_session = None
_index = None             # (indices into the output, BirdNET 2.4 labels)


def model_dir() -> Path:
    from ..config import settings
    return Path(settings.ai_models_dir) / "birdnet3"


def _path(key: str) -> Path:
    return model_dir() / os.path.basename(FILES[key])


def installed() -> bool:
    return all(_path(k).exists() for k in ("model", "labels"))


def status() -> dict:
    return model_status(_state, installed(), _path("model"))


def model_status(state: dict, ready: bool, model: Path) -> dict:
    """What Settings shows for a downloadable model (perch.py uses it too)."""
    s = dict(state)
    if ready and s["state"] != "downloading":
        s["state"] = "ready"
        s["size_mb"] = round(model.stat().st_size / 1e6)
    elif s["state"] == "idle":
        s["state"] = "missing"
    try:
        import onnxruntime  # noqa: F401
    except ImportError:
        s.update(state="error", error="onnxruntime is not installed on this server")
    return s


def _expected_sha(repo: str) -> dict:
    with urllib.request.urlopen(f"{repo}/SHA256SUMS", timeout=30) as r:
        out = {}
        for line in r.read().decode().splitlines():
            parts = line.split()
            if len(parts) == 2:
                out[parts[1].lstrip("*./")] = parts[0]
        return out


def _download():
    fetch_model(LABEL, REPO, FILES, model_dir(), _state)


def fetch_model(name: str, repo: str, files: dict, d: Path, state: dict):
    """Download a model's files to d, checked against the repository's
    SHA256SUMS, with progress in state."""
    try:
        d.mkdir(parents=True, exist_ok=True)
        try:
            sums = _expected_sha(repo)
        except Exception as e:
            logger.warning("%s: couldn't read SHA256SUMS (%s); downloading without the check", name, e)
            sums = {}
        for key, rel in files.items():
            dest = d / os.path.basename(rel)
            if dest.exists():
                continue
            tmp = dest.with_suffix(dest.suffix + ".part")
            h = hashlib.sha256()
            with urllib.request.urlopen(f"{repo}/{rel}", timeout=60) as r, open(tmp, "wb") as f:
                state["total"] = int(r.headers.get("Content-Length") or 0) if key == "model" else state["total"]
                state["bytes"] = 0
                while True:
                    b = r.read(1 << 20)
                    if not b:
                        break
                    f.write(b); h.update(b)
                    if key == "model":
                        state["bytes"] += len(b)
            want = sums.get(rel)
            if want and h.hexdigest() != want:
                tmp.unlink(missing_ok=True)
                raise RuntimeError(f"{os.path.basename(rel)} failed its checksum")
            tmp.rename(dest)
        state.update(state="ready", error=None)
        logger.info("%s model ready in %s", name, d)
    except Exception as e:
        state.update(state="error", error=str(e))
        logger.error("%s download failed: %s", name, e)


def ensure_downloaded() -> dict:
    """Start the download in the background if the model isn't here yet."""
    with _lock:
        if not installed() and _state["state"] != "downloading":
            _state.update(state="downloading", error=None, bytes=0, total=0)
            threading.Thread(target=_download, name="birdnet3-download", daemon=True).start()
    return status()


def onnx_session(model: Path):
    import onnxruntime as ort
    so = ort.SessionOptions()
    from .. import CPU_THREADS
    so.intra_op_num_threads = min(CPU_THREADS, os.cpu_count() or 2)
    so.inter_op_num_threads = 1
    # onnxruntime's workers spin between runs by default; with an upload
    # every ~30 s that kept them busy. Sleep instead.
    so.add_session_config_entry("session.intra_op.allow_spinning", "0")
    so.add_session_config_entry("session.inter_op.allow_spinning", "0")
    return ort.InferenceSession(str(model), so, providers=["CPUExecutionProvider"])


def label_index(model_labels: list, map_file: Path) -> tuple:
    """(indices into the model's output, their Chirp names) for the labels
    map_file maps to a species Chirp knows: BirdNET 2.4's, or one of
    more_species."""
    mapping = {}
    for line in map_file.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#") and "\t" in line:
            a, b = line.split("\t", 1)
            mapping[a] = b
    from . import more_species
    from .birdnet_pass import labels as v24_labels
    known = set(v24_labels()) | set(more_species.species())
    idx, labs = [], []
    for i, l in enumerate(model_labels):
        t = mapping.get(l)
        if t and t in known:
            idx.append(i); labs.append(t)
    return np.array(idx), labs


def _load():
    global _session, _index
    with _lock:
        if _session is not None:
            return
        sess = onnx_session(_path("model"))
        labels3 = [l.strip() for l in _path("labels").read_text(encoding="utf-8").splitlines() if l.strip()]
        _index = label_index(labels3, MAP_FILE)
        _session = sess
        logger.info("BirdNET v3 loaded: %d of %d labels map to Chirp species", len(_index[0]), len(labels3))


def _audio(wav_path: str) -> np.ndarray:
    import librosa
    y, _ = librosa.load(wav_path, sr=SR, mono=True)
    return y.astype(np.float32)


def scores(y: np.ndarray) -> tuple:
    """Window starts (s) and scores [windows, mapped labels] for 32 kHz audio."""
    _load()
    return window_scores(_session, _index[0], y)


def window_scores(session, idx, y: np.ndarray, output: Optional[str] = None) -> tuple:
    """Window starts (s) and the model's scores for the labels at idx."""
    n, hop = int(WINDOW * SR), int(HOP * SR)
    starts, rows = [], []
    iname = session.get_inputs()[0].name
    oname = output or session.get_outputs()[0].name
    last = max(0, len(y) - n)
    pos = list(range(0, last + 1, hop))
    if not pos or pos[-1] < last:
        pos.append(last)          # the tail is scored too, not dropped
    for p in pos:
        w = y[p:p + n]
        if len(w) < n:
            w = np.pad(w, (0, n - len(w)))
        out = session.run([oname], {iname: w[None, :]})[0][0]
        rows.append(out[idx])
        starts.append(p / SR)
    return np.array(starts), np.array(rows, dtype=np.float32)


def to_detections(starts, S, labs: list, dur: float, lat, lon, when, min_conf: float) -> list:
    """Detection dicts for scores at or above min_conf, species expected at
    the location only, by start time."""
    from . import more_species
    more, here = more_species.species(), more_species.expected(lat, lon, when)
    allowed = None
    if lat is not None and lon is not None:
        from .birdnet_pass import allowed_labels
        allowed = allowed_labels(lat, lon, when)
    # A model can have two labels for one Chirp name (a split species):
    # one detection per name and window, at the higher score.
    cols = {}
    for j, lbl in enumerate(labs):
        if (lbl not in here) if lbl in more else (allowed is not None and lbl not in allowed):
            continue
        cols.setdefault(lbl, []).append(j)
    out = []
    for lbl, js in cols.items():
        col = S[:, js].max(axis=1)
        for i in np.where(col >= min_conf)[0]:
            sci, com = lbl.split("_", 1)
            out.append({"label": lbl, "common_name": com, "scientific_name": sci,
                        "confidence": float(col[i]), "start_time": float(starts[i]),
                        "end_time": float(min(dur, starts[i] + WINDOW))})
    out.sort(key=lambda d: (d["start_time"], -d["confidence"]))
    return out


def analyze(wav_path: str, *, lat: Optional[float] = None, lon: Optional[float] = None,
            when=None, min_conf: float = DEFAULT_MIN_CONF, start_utc=None,
            owls: bool = True, diag: Optional[dict] = None) -> list:
    """BirdNET-2.4-style detection dicts (label, common_name, scientific_name,
    confidence, start_time, end_time), Chirp names, location-filtered.
    owls: apply owl_check (start_utc, the recording's start, enables the
    daylight rule)."""
    if not installed():
        raise RuntimeError("BirdNET v3 model isn't downloaded yet")
    t0 = time.time()
    y = _audio(wav_path)
    if len(y) < SR * 0.5:
        return []
    starts, S = scores(y)
    dur = len(y) / SR
    out = to_detections(starts, S, _index[1], dur, lat, lon, when, min_conf)
    if owls:
        out = owl_check(out, wav_path, lat=lat, lon=lon, start_utc=start_utc, diag=diag)
    logger.info("BirdNET v3: %d detection(s) in %.1f s of audio (%.1f s)", len(out), dur, time.time() - t0)
    return out


# Owl checks for BirdNET v3 (birdnet_pass's rules are tuned to 2.4's scores).
# An owl window needs a hoot at that owl's pitch (birdnet_pass.tonal_events),
# and in daylight a score of at least DAY_OWL_MIN; then one owl species per
# recording unless a second is about as strong (consolidate_owl_species).
# Natick, 15 Oct 2026: a Great Horned Owl hooting at 328 Hz from 7:13 to
# 7:19 pm kept 33 of 35 windows; a 0.61 "Great Horned Owl" at 4:59 pm
# (daylight, coo-like notes) was dropped.
DAY_OWL_MIN = 0.80


def owl_check(dets: list, wav_path: str, *, lat=None, lon=None, start_utc=None,
              diag: Optional[dict] = None) -> list:
    from . import birdnet_pass as bp
    owls = [d for d in dets if bp.is_low_owl(d["common_name"])]
    if not owls:
        return dets
    y48 = bp._read_mono_48k(wav_path)
    events = bp.tonal_events(y48, bp.SAMPLE_RATE)
    daylight = False
    if start_utc is not None and lat is not None and lon is not None:
        try:
            daylight = bp.sun_altitude(lat, lon, start_utc) > 0
        except Exception:
            daylight = False
    dropped = {}
    kept = []
    for d in owls:
        lo, hi = bp.OWL_PITCH_HZ.get(d["common_name"], bp.GENERIC_OWL_PITCH)
        hooted = any(lo <= p <= hi for p in bp._hoot_pitches(events, d["start_time"], d["end_time"]))
        if not hooted:
            dropped[d["common_name"]] = "no hoot at its pitch"
        elif daylight and d["confidence"] < DAY_OWL_MIN:
            dropped[d["common_name"]] = "daylight"
        else:
            kept.append(d)
    best = {}
    for d in kept:
        best[d["common_name"]] = max(best.get(d["common_name"], 0.0), d["confidence"])
    keep_names = set(bp.consolidate_owl_species(best))
    for n in set(best) - keep_names:
        dropped[n] = "outscored by another owl"
    out = [d for d in dets if not bp.is_low_owl(d["common_name"])] + \
          [d for d in kept if d["common_name"] in keep_names]
    out.sort(key=lambda d: (d["start_time"], -d["confidence"]))
    if diag is not None:
        diag["owls_dropped"] = dropped
    if dropped:
        logger.info("BirdNET v3 owl check dropped %s", ", ".join(f"{k} ({v})" for k, v in dropped.items()))
    return out


def summarize(dets: list) -> dict:
    """Best score and window count per species."""
    best = {}
    for d in dets:
        b = best.setdefault(d["common_name"], {"common_name": d["common_name"],
                                                "scientific_name": d["scientific_name"],
                                                "confidence": 0.0, "windows": 0})
        b["confidence"] = max(b["confidence"], d["confidence"]); b["windows"] += 1
    return best
