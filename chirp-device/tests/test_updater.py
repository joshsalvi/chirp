"""Updates from the server: checks, swap, automatic step back."""
import importlib
import os
import shutil
import sys
import tarfile
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SRC))


@pytest.fixture
def pi(tmp_path, monkeypatch):
    """A copy of the station in a folder, on version 1.5.0, with the person's own config and recordings."""
    import chirp_guard
    root = tmp_path / "chirp"
    root.mkdir()
    for n in chirp_guard.MANAGED:
        a = SRC / n
        if a.is_dir():
            shutil.copytree(a, root / n, ignore=shutil.ignore_patterns("__pycache__"))
        elif a.exists():
            shutil.copy2(a, root / n)
    (root / "VERSION").write_text("1.5.0\n")
    (root / "config.yaml").write_text("mine: true\n")
    (root / "recordings").mkdir()
    (root / "recordings" / "owl.wav").write_bytes(b"x")
    guard = importlib.reload(chirp_guard)
    for k, v in (("HERE", str(root)), ("STATE", str(root / "state")), ("FILE", str(root / "state" / "update.json")),
                 ("RELEASES", str(root / "state" / "releases"))):
        monkeypatch.setattr(guard, k, v)
    monkeypatch.setitem(guard.put_in_place.__globals__, "HERE", str(root))
    monkeypatch.setattr(guard.put_in_place, "__defaults__", (str(root),))
    import chirp.updater as updater
    monkeypatch.setattr(updater, "guard", guard)
    return root, guard, updater


def package(tmp_path, root, version, extra=None):
    src = tmp_path / f"src-{version}"
    shutil.copytree(root, src, ignore=shutil.ignore_patterns("state", "recordings", "config.yaml"))
    (src / "VERSION").write_text(version + "\n")
    (src / "chirp" / "marker.py").write_text(f"V = {version!r}\n")
    if extra:
        extra(src)
    out = tmp_path / f"{version}.tar.gz"
    with tarfile.open(out, "w:gz") as t:
        for p in sorted(src.iterdir()):
            t.add(p, p.name)
    return out


def run(updater, u, version, pkg, sha=None):
    u._download = lambda v, path: shutil.copy2(pkg, path)
    u._busy.acquire()
    u._run(version, sha or updater.sha256_of(str(pkg)))


def test_update_keeps_the_persons_files(pi, tmp_path):
    root, guard, updater = pi
    u = updater.Updater("http://s", "k", lambda: "d", "1.5.0")
    run(updater, u, "1.5.1", package(tmp_path, root, "1.5.1"))
    assert u.restart_requested and (root / "VERSION").read_text().strip() == "1.5.1"
    assert (root / "config.yaml").read_text() == "mine: true\n" and (root / "recordings" / "owl.wav").exists()
    assert guard.read()["state"] == "trying"
    new = updater.Updater("http://s", "k", lambda: "d", "1.5.1")
    assert new.kept() == ["1.5.0"]
    new.heartbeat_ok()
    assert guard.read()["state"] == "ok"


@pytest.mark.parametrize("break_it", ["checksum", "syntax", "version", "outside"])
def test_a_bad_package_changes_nothing(pi, tmp_path, break_it):
    root, guard, updater = pi
    u = updater.Updater("http://s", "k", lambda: "d", "1.5.0")
    pkg = package(tmp_path, root, "1.5.1", (lambda s: (s / "chirp" / "bad.py").write_text("def (")) if break_it == "syntax" else None)
    if break_it == "outside":
        import io
        pkg = tmp_path / "evil.tar.gz"
        with tarfile.open(pkg, "w:gz") as t:
            i = tarfile.TarInfo("../../evil")
            i.size = 1
            t.addfile(i, io.BytesIO(b"x"))
    run(updater, u, "1.5.2" if break_it == "version" else "1.5.1", pkg, "0" * 64 if break_it == "checksum" else None)
    assert not u.restart_requested and (root / "VERSION").read_text().strip() == "1.5.0"
    assert u.status()["state"] == "failed" and u.status()["error"]
    assert not (tmp_path / "evil").exists()


def test_goes_back_when_the_new_version_wont_start(pi, tmp_path, monkeypatch):
    root, guard, updater = pi
    u = updater.Updater("http://s", "k", lambda: "d", "1.5.0")
    run(updater, u, "1.5.1", package(tmp_path, root, "1.5.1"))
    exits = []
    monkeypatch.setattr(guard.os, "_exit", exits.append)
    for _ in range(guard.MAX_STARTS):
        guard.check()
    assert not exits
    guard.check()
    assert exits == [75] and (root / "VERSION").read_text().strip() == "1.5.0"
    assert not (root / "chirp" / "marker.py").exists() and guard.read()["state"] == "rolled_back"
    # The same version isn't tried again by itself, only when asked.
    back = updater.Updater("http://s", "k", lambda: "d", "1.5.0")
    ran = []
    back._run = lambda v, s: ran.append(v)
    back.offer({"version": "1.5.1", "sha256": "x"})
    assert ran == []
    back.offer({"version": "1.5.1", "sha256": "x", "retry": True})
    assert ran == ["1.5.1"]


def test_goes_back_when_it_cant_reach_the_server(pi, tmp_path, monkeypatch):
    root, guard, updater = pi
    run(updater, updater.Updater("http://s", "k", lambda: "d", "1.5.0"), "1.5.1", package(tmp_path, root, "1.5.1"))
    new = updater.Updater("http://s", "k", lambda: "d", "1.5.1")
    new.check_reached()
    assert not new.restart_requested
    new._started -= updater.REACH_SERVER_SECONDS + 1
    new.check_reached()
    assert new.restart_requested and (root / "VERSION").read_text().strip() == "1.5.0"


def test_rolling_back_from_the_server_uses_the_same_path(pi, tmp_path):
    root, guard, updater = pi
    pkg = package(tmp_path, root, "1.4.9")
    u = updater.Updater("http://s", "k", lambda: "d", "1.5.0")
    run(updater, u, "1.4.9", pkg)
    assert (root / "VERSION").read_text().strip() == "1.4.9"


def test_disconnected_is_not_online(monkeypatch):
    from chirp import ble_provisioning as b

    class R:
        returncode = 0
    for text, want in (("connected\n", True), ("connected (site only)\n", True), ("disconnected\n", False), ("connecting\n", False)):
        R.stdout = text
        monkeypatch.setattr(b.subprocess, "run", lambda *a, **k: R)
        assert b.is_online() is want, text
