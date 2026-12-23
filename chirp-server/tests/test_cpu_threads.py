"""Thread pools are capped and told not to spin (2400% CPU at idle on a 32-thread host)."""
import os


def test_thread_pools_capped_before_imports():
    import app
    assert 1 <= app.CPU_THREADS <= 8
    for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "TF_NUM_INTRAOP_THREADS"):
        assert int(os.environ[k]) <= app.CPU_THREADS
    assert os.environ["OMP_WAIT_POLICY"] == "PASSIVE"
    assert os.environ["TF_ENABLE_ONEDNN_OPTS"] == "0"       # 366x slower Nighthawk with it on


def test_onnxruntime_sessions_do_not_spin():
    src = open(os.path.join(os.path.dirname(__file__), "..", "app", "services", "birdnet3.py")).read()
    assert '"session.intra_op.allow_spinning", "0"' in src and "CPU_THREADS" in src
