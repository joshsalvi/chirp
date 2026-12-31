"""Staying up without a microphone, and joining a Tailscale network from the check-in reply."""
import os
import sys
import types

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from chirp import tailscale_manager as ts  # noqa: E402


class FakeCli:
    def __init__(self, ip="", up=(0, "")):
        self.ip, self.up, self.calls = ip, up, []

    def __call__(self, cmd, **_):
        self.calls.append(cmd[1:])
        if cmd[1] == "ip":
            return types.SimpleNamespace(returncode=0 if self.ip else 1, stdout=self.ip, stderr="")
        if cmd[1] == "up":
            if self.up[0] == 0:
                self.ip = "100.64.0.9\n"
            return types.SimpleNamespace(returncode=self.up[0], stdout="", stderr=self.up[1])
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")


@pytest.fixture
def net(monkeypatch, tmp_path):
    monkeypatch.setattr(ts, "STATE_PATH", str(tmp_path / "state" / "tailnet.json"))
    monkeypatch.setattr(ts.shutil, "which", lambda n: "/usr/bin/tailscale")

    def make(cli, server="https://a.example"):
        monkeypatch.setattr(ts.subprocess, "run", cli)
        return ts.TailscaleManager({"server_sync": {"server_url": server}})
    return make


OFFER = {"login_server": "https://hs.example", "auth_key": "k" * 40}


def joined(m):
    m.join(OFFER)
    m._joining.join(5)
    if m._thread:
        for _ in range(100):
            if m.get_ip():
                break
            ts.time.sleep(0.02)


def test_join_then_restart(net):
    cli = FakeCli()
    m = net(cli)
    m.start()
    assert not m.enabled and not cli.calls
    joined(m)
    assert m.get_ip() == "100.64.0.9" and m.error is None and m.auth_key == ""
    assert "k" * 40 not in open(ts.STATE_PATH).read()
    m.stop()
    again = net(cli)
    again.start()
    assert again.enabled and again.login_server == "https://hs.example"
    again.stop()


def test_moving_to_another_server_leaves_the_network(net):
    cli = FakeCli()
    m = net(cli)
    joined(m)
    m.stop()
    other = net(cli, "https://b.example")
    other.start()
    assert ["logout"] in cli.calls and not other.enabled and not os.path.exists(ts.STATE_PATH)


def test_leaves_someone_elses_network_alone(net):
    cli = FakeCli(ip="100.101.1.1\n")
    m = net(cli)
    joined(m)
    assert "already on" in m.error and not any(c[0] == "up" for c in cli.calls)


def test_says_why_it_failed(net):
    m = net(FakeCli(up=(1, "Access denied: checkprefs access denied")))
    joined(m)
    assert "isn't allowed" in m.error and not m.enabled and not os.path.exists(ts.STATE_PATH)
    m = net(FakeCli(up=(1, "invalid key: expired")))
    joined(m)
    assert "expired" in m.error


def test_no_mic_is_zero_not_one(monkeypatch):
    sd = types.SimpleNamespace(query_devices=lambda *a: [])
    monkeypatch.setitem(sys.modules, "sounddevice", sd)
    sys.modules.pop("chirp.audio", None)
    from chirp.server_sync import _get_mic_info
    assert _get_mic_info({"audio": {"device_name_hints": ["USB"]}}) == (0, [])
    from chirp.audio import microphones
    assert microphones({}) == []
    sd.query_devices = lambda *a: [{"name": "sysdefault", "max_input_channels": 128, "default_samplerate": 48000},
                                   {"name": "Blue Yeti", "max_input_channels": 2, "default_samplerate": 48000}]
    assert [m.name for m in microphones({"audio": {"device_name_hints": ["USB"]}})] == ["Blue Yeti"]
    sys.modules.pop("chirp.audio", None)
