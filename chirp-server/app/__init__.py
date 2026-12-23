"""Chirp server.

Thread pools: NumPy's OpenBLAS, TensorFlow, OpenMP (torch) and onnxruntime
each default to one thread per core, and several spin while they wait for
work. On a 32-thread host that showed as ~2400% CPU with the server idle.
Cap them before any of those libraries is imported; set CHIRP_CPU_THREADS
to change the cap (BirdNET's own interpreters use CHIRP_BIRDNET_THREADS).

TensorFlow's oneDNN path made Nighthawk 366x slower on the production CPU
(5.86 s vs 0.016 s per 1-second window), so a night of audio never caught up.
It's off unless TF_ENABLE_ONEDNN_OPTS is set. (BirdNET uses TF Lite; unaffected.)
"""
import os as _os

CPU_THREADS = max(1, int(_os.environ.get("CHIRP_CPU_THREADS", "4") or 4))
for _k, _v in {
    "OMP_NUM_THREADS": CPU_THREADS,
    "OPENBLAS_NUM_THREADS": CPU_THREADS,
    "MKL_NUM_THREADS": CPU_THREADS,
    "NUMEXPR_NUM_THREADS": CPU_THREADS,
    "VECLIB_MAXIMUM_THREADS": CPU_THREADS,
    "TF_NUM_INTRAOP_THREADS": CPU_THREADS,
    "TF_NUM_INTEROP_THREADS": 2,
    "OMP_WAIT_POLICY": "PASSIVE",      # sleep, don't spin, between parallel sections
    "GOMP_SPINCOUNT": 0,
    "KMP_BLOCKTIME": 0,
    "TF_ENABLE_ONEDNN_OPTS": 0,
}.items():
    _os.environ.setdefault(_k, str(_v))
