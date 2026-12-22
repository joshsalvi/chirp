"""Stations on the home network are reached over LAN first (0.5.19.bn)."""
from types import SimpleNamespace


def test_auto_prefers_home_lan(monkeypatch):
    from app.services import device_net as dn
    monkeypatch.setattr(dn, "server_on_tailnet", lambda: True)
    home = SimpleNamespace(ip_address="192.168.1.209", tailscale_ip="100.64.0.1", connect_via="auto")
    assert dn.candidates(home) == ["192.168.1.209", "100.64.0.1"]
    away = SimpleNamespace(ip_address="73.12.4.9", tailscale_ip="100.64.0.7", connect_via="auto")
    assert dn.candidates(away) == ["100.64.0.7", "73.12.4.9"]
    assert dn.candidates(SimpleNamespace(ip_address="192.168.1.209", tailscale_ip="100.64.0.1", connect_via="tailscale")) == ["100.64.0.1"]
    monkeypatch.setattr(dn, "server_on_tailnet", lambda: False)
    assert dn.candidates(home) == ["192.168.1.209"]
