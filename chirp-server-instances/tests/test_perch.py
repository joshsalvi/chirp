"""Google Perch v2 as the detection model. The real-model check runs when
CHIRP_TEST_PERCH_DIR holds perch2/ (with CHIRP_TEST_BIRD_WAV)."""
import datetime
import os

import numpy as np
import pytest
import soundfile as sf


def _map():
    from app.services import perch
    return dict(l.split("\t", 1) for l in perch.MAP_FILE.read_text(encoding="utf-8").splitlines()
                if "\t" in l and not l.startswith("#"))


def test_label_map_keeps_chirp_names():
    pytest.importorskip("birdnetlib")
    from app.services import more_species
    from app.services.birdnet_pass import labels
    m, known = _map(), set(labels()) | set(more_species.species())
    assert len(m) > 6400 and all(v in known for v in m.values())
    assert m["Dumetella carolinensis"] == "Dumetella carolinensis_Gray Catbird"
    assert m["Cyanocitta cristata"] == "Cyanocitta cristata_Blue Jay"


def test_confidence_scale():
    from app.services import perch
    c = perch.confidence(np.array([4.0, 10.0, 16.0]))
    assert abs(c[1] - 0.5) < 1e-6 and c[0] < 0.1 and c[2] > 0.9


class _Session:
    """Stands in for the ONNX model: a fixed raw score for one label."""
    def __init__(self, n, hit, raw):
        self.n, self.hit, self.raw = n, hit, raw

    def get_inputs(self):
        return [type("I", (), {"name": "inputs"})()]

    def get_outputs(self):
        return [type("O", (), {"name": "embedding", "shape": [1, 8]})(), type("O", (), {"name": "label", "shape": [1, self.n]})()]

    def run(self, names, feed):
        assert names == ["label"] and feed["inputs"].shape == (1, 160000)
        out = np.full((1, self.n), -5.0, dtype=np.float32); out[0, self.hit] = self.raw
        return [out]


def test_labels_line_up_and_low_scores_are_dropped(tmp_path, monkeypatch):
    """The label file starts with a header line; names must not shift by one."""
    pytest.importorskip("birdnetlib")
    from app.config import settings
    from app.services import birdnet3, perch
    monkeypatch.setattr(settings, "ai_models_dir", str(tmp_path))
    d = tmp_path / "perch2"; d.mkdir()
    names = ["Not a bird", "Cyanocitta cristata", "Turdus migratorius"]
    (d / "perch_v2_labels.txt").write_text("inat2024_fsd50k\n" + "\n".join(names) + "\n")
    (d / "perch_v2_no_dft_fp32.onnx").write_bytes(b"x")
    wav = str(tmp_path / "a.wav"); sf.write(wav, np.zeros(32000 * 6, dtype=np.float32), 32000)
    for raw, want in ((14.0, {"Blue Jay"}), (6.0, set())):
        monkeypatch.setattr(perch, "_session", None); monkeypatch.setattr(perch, "_index", None)
        monkeypatch.setattr(birdnet3, "onnx_session", lambda p, r=raw: _Session(3, 1, r))
        dets = perch.analyze(wav, min_conf=0.5)
        assert {x["common_name"] for x in dets} == want
    monkeypatch.setattr(perch, "_session", None); monkeypatch.setattr(perch, "_index", None)


@pytest.mark.skipif(not (os.environ.get("CHIRP_TEST_PERCH_DIR") and os.environ.get("CHIRP_TEST_BIRD_WAV")),
                    reason="Perch model or test recording not available")
def test_real_model(monkeypatch):
    from app.config import settings
    from app.services import perch
    monkeypatch.setattr(settings, "ai_models_dir", os.environ["CHIRP_TEST_PERCH_DIR"])
    dets = perch.analyze(os.environ["CHIRP_TEST_BIRD_WAV"], lat=42.28, lon=-71.35, when=datetime.date(2026, 11, 6))
    assert "Blue Jay" in {d["common_name"] for d in dets}
