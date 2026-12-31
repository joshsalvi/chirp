"""Setting up another Pi from this station (chirp/setup_helper.py)."""
import base64
import os
import subprocess
import sys
import tempfile
import time

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from chirp import pi_scan, setup_helper as h  # noqa: E402


def locked(public_key, text):
    """What the admin's browser does (frontend/src/lib/seal.js)."""
    with tempfile.NamedTemporaryFile() as f:
        f.write(base64.b64decode(public_key)); f.flush()
        return base64.b64encode(subprocess.run(
            ["openssl", "pkeyutl", "-encrypt", "-pubin", "-keyform", "DER", "-inkey", f.name, "-pkeyopt", "rsa_padding_mode:oaep",
             "-pkeyopt", "rsa_oaep_md:sha256", "-pkeyopt", "rsa_mgf1_md:sha256"], input=text.encode(), capture_output=True, check=True).stdout).decode()


def helper(monkeypatch, enabled=True):
    said = []
    monkeypatch.setattr(h, "find_pis", lambda ip: [{"ip": "192.168.1.60", "hostname": "raspberrypi", "ssh": True}])
    s = h.SetupHelper(lambda t, b: said.append((t, b)) or True, lambda: "192.168.1.5", enabled)

    def do(**task):
        said.clear()
        s.take(task)
        for _ in range(200):
            if s._busy.acquire(blocking=False):
                s._busy.release()
                break
            time.sleep(0.05)
        return said[-1][1] if said else None
    return s, do


def test_password_survives_the_trip():
    k = h.OneTimeKey()
    assert k.open(locked(k.public, "p@ss 'w\u00f6rd\" $x")) == "p@ss 'w\u00f6rd\" $x"


@pytest.mark.parametrize("ip,ok", [("192.168.1.60", True), ("192.168.1.5", False), ("192.168.2.60", False), ("8.8.8.8", False),
                                   ("127.0.0.1", False), ("-oProxyCommand=x", False), ("", False)])
def test_only_this_network(ip, ok):
    if ok:
        assert h.check_target(ip, "192.168.1.5") == ip
    else:
        with pytest.raises(h.Problem):
            h.check_target(ip, "192.168.1.5")


def test_neighbours(tmp_path):
    f = tmp_path / "arp"
    f.write_text("IP address       HW type     Flags       HW address            Mask     Device\n"
                 "192.168.1.60     0x1         0x2         2C:CF:67:00:11:22     *        wlan0\n"
                 "192.168.1.61     0x1         0x0         00:00:00:00:00:00     *        wlan0\n")
    n = pi_scan.neighbours(str(f))
    assert n == {"192.168.1.60": "2c:cf:67:00:11:22"} and n["192.168.1.60"].startswith(pi_scan.PI_MACS)


def test_find_then_install(monkeypatch):
    s, do = helper(monkeypatch)
    ran = []

    class Fake:
        def __init__(self, ip, user, password): ran.append((ip, user, password))
        def run(self, command, stdin="", timeout=40):
            ran.append((command, stdin))
            return "aarch64" if "uname" in command else "== 4/4 Starting\nCHIRP-DONE" if "tail" in command else ""
        def close(self): ran.append("closed")
    monkeypatch.setattr(h, "Ssh", Fake)
    monkeypatch.setattr(h.time, "sleep", lambda s, real=time.sleep: real(min(s, 0.01)))
    r = do(id="a1", kind="find")
    assert r["state"] == "done" and s.in_a_hurry()
    task = dict(kind="install", ip="192.168.1.60", username="pi", files={"run.sh": "x", "start.sh": "y"}, secret=locked(r["public_key"], "secret pw"))
    r = do(id="a2", **task)
    assert "CHIRP-DONE" in r["log"] and ran[0] == ("192.168.1.60", "pi", "secret pw") and ran[-1] == "closed"
    assert not any("secret pw" in c for c, *_ in [x for x in ran[1:] if isinstance(x, tuple)])   # never on a command line
    assert do(id="a3", **task)["state"] == "failed"                                              # one key, one sign-in


def test_refusals(monkeypatch):
    s, do = helper(monkeypatch)
    do(id="b1", kind="find")
    assert do(id="b1", kind="find") is None                       # repeated until answered; done once
    assert "username" in do(id="b2", kind="install", ip="192.168.1.60", username="-oProxyCommand=x", files={"run.sh": ""}, secret="")["error"]
    assert "understand" in do(id="b3", kind="install", ip="192.168.1.60", username="pi", files={"../x.sh": ""}, secret="")["error"]
    assert do(id="b4", kind="reboot")["state"] == "failed"
    _, off = helper(monkeypatch, enabled=False)
    assert "turned off" in off(id="c1", kind="find")["error"]
