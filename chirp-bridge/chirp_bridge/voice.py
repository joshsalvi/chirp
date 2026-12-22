"""
Speech check for bridge clips (Virtual Stations, milestone 2).

Cameras hear people. Before a clip leaves the house, the bridge runs the
Silero voice-activity model (MIT license, ~2 MB, CPU only) over it. A clip
with at least MIN_SPEECH_S of speech is flagged in its metadata
(privacy.speech); the server still identifies its birds, then replaces the
audio with silence, so the detection is kept and the voices are not.

The model is optional: without onnxruntime or the model file the check is
off and says so once in the log.
"""
from __future__ import annotations

import logging
import os
from typing import Optional

import numpy as np

logger = logging.getLogger("chirp_bridge")

MODEL_PATH = os.environ.get("CHIRP_VAD_MODEL", "/app/models/silero_vad.onnx")
SR = 16000
CHUNK = 512          # 32 ms at 16 kHz, the model's frame
CONTEXT = 64         # samples of the previous frame the model expects in front
THRESHOLD = 0.6
MIN_SPEECH_S = 0.6


def _to_16k(samples: np.ndarray, rate: int) -> np.ndarray:
    """Band-limit and resample to 16 kHz with an FFT (clips are short)."""
    if rate == SR:
        return samples.astype(np.float32)
    n = int(round(len(samples) * SR / rate))
    spec = np.fft.rfft(samples.astype(np.float64))
    keep = n // 2 + 1
    out = np.fft.irfft(spec[:keep], n) * (n / len(samples))
    return out.astype(np.float32)


class VoiceCheck:
    def __init__(self, model_path: str = MODEL_PATH):
        self.session = None
        try:
            import onnxruntime as ort
            if os.path.exists(model_path):
                opts = ort.SessionOptions()
                opts.intra_op_num_threads = 1
                opts.inter_op_num_threads = 1
                self.session = ort.InferenceSession(model_path, sess_options=opts, providers=["CPUExecutionProvider"])
        except Exception as e:  # noqa: BLE001
            logger.warning("speech check unavailable: %s", e)
        if self.session is None:
            logger.warning("speech check is off (no model at %s): clips with talking will keep their audio", model_path)

    @property
    def available(self) -> bool:
        return self.session is not None

    def speech_seconds(self, samples: np.ndarray, rate: int) -> Optional[float]:
        """Seconds of speech in the clip, or None when the check is off."""
        if self.session is None:
            return None
        x = _to_16k(samples, rate)
        state = np.zeros((2, 1, 128), dtype=np.float32)
        context = np.zeros(CONTEXT, dtype=np.float32)
        sr = np.array(SR, dtype=np.int64)
        speech = 0
        for i in range(0, len(x) - CHUNK + 1, CHUNK):
            frame = x[i:i + CHUNK]
            inp = np.concatenate([context, frame])[None, :]
            prob, state = self.session.run(None, {"input": inp, "state": state, "sr": sr})
            context = frame[-CONTEXT:]
            if float(prob.ravel()[0]) >= THRESHOLD:
                speech += 1
        return round(speech * CHUNK / SR, 2)

    def has_speech(self, samples: np.ndarray, rate: int) -> Optional[bool]:
        s = self.speech_seconds(samples, rate)
        return None if s is None else s >= MIN_SPEECH_S
