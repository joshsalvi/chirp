"""Chirp server.

Thread pools: NumPy's OpenBLAS, TensorFlow, OpenMP (torch) and onnxruntime
each default to one thread per core, and several spin while they wait for
work. On a 32-thread host that showed as ~2400% CPU with the server idle.
Cap them before any of those libraries is imported; set CHIRP_CPU_THREADS
to change the cap (BirdNET's own interpreters use CHIRP_BIRDNET_THREADS).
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
}.items():
    _os.environ.setdefault(_k, str(_v))
