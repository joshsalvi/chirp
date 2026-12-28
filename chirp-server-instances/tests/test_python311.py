"""The image runs Python 3.11 (see Dockerfile). Newer local Pythons accept
syntax 3.11 rejects (e.g. backslashes inside f-string braces), so compile
the app with 3.11 when it's installed."""
import pathlib
import shutil
import subprocess

import pytest

APP = pathlib.Path(__file__).resolve().parent.parent / "app"


def test_app_compiles_on_python311():
    py = shutil.which("python3.11")
    if not py:
        pytest.skip("python3.11 not installed")
    files = [str(p) for p in APP.rglob("*.py")]
    r = subprocess.run([py, "-c", "import sys,ast\nfor f in sys.argv[1:]: ast.parse(open(f).read(), f)", *files],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
