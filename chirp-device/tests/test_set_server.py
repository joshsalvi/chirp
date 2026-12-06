"""tools/set_server.py writes the server and key into config.yaml without
touching comments or other settings."""
import os
import shutil
import subprocess
import sys

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def test_sets_both_sections_and_keeps_the_rest(tmp_path):
    cfg = tmp_path / "config.yaml"
    shutil.copy(os.path.join(ROOT, "config.yaml.public"), cfg)
    before = yaml.safe_load(cfg.read_text())
    comments = sum(1 for line in cfg.read_text().splitlines() if line.strip().startswith("#"))
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "set_server.py"), str(cfg),
                        "--server", "http://192.168.1.50:8768/", "--key", "chirp-abc_123", "--name", "Garden Pi"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    after = yaml.safe_load(cfg.read_text())
    assert after["upload"]["server_url"] == "http://192.168.1.50:8768/api/v1/recordings/upload"
    assert after["upload"]["api_key"] == after["server_sync"]["api_key"] == "chirp-abc_123"
    assert after["server_sync"]["server_url"] == "http://192.168.1.50:8768"
    assert after["server_sync"]["device_name"] == "Garden Pi" and after["server_sync"]["enabled"] is True
    for k in before:
        if k not in ("upload", "server_sync"):
            assert after[k] == before[k], k
    assert sum(1 for line in cfg.read_text().splitlines() if line.strip().startswith("#")) == comments


def test_adds_missing_section(tmp_path):
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    from set_server import set_values
    out = set_values("audio:\n  rate: 48000\n", "server_sync", {"enabled": True, "api_key": "k"})
    assert yaml.safe_load(out) == {"audio": {"rate": 48000}, "server_sync": {"enabled": True, "api_key": "k"}}
    out = set_values("server_sync:\n  enabled: false\nother: 1\n", "server_sync", {"enabled": True, "api_key": "k"})
    assert yaml.safe_load(out) == {"server_sync": {"enabled": True, "api_key": "k"}, "other": 1}
