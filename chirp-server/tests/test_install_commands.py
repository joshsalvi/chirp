"""The Docker commands on the setup page and in the app come from scripts/install-commands.py."""
import importlib.util
import json
import os

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
FORK = os.path.dirname(HERE)
SCRIPT = os.path.join(os.path.dirname(FORK), "scripts", "install-commands.py")


@pytest.fixture
def ic():
    if not os.path.exists(SCRIPT):
        pytest.skip("scripts/ isn't here")
    spec = importlib.util.spec_from_file_location("install_commands", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_pages_match_the_list(ic):
    page = open(os.path.join(FORK, "frontend/public/setup.html"), encoding="utf-8").read()
    assert ic.to_html("chirp-bridge") in page and ic.to_html("chirp") in page
    app = json.load(open(os.path.join(FORK, "frontend/src/lib/installCommands.json"), encoding="utf-8"))
    assert app["bridge"] == {s: ic.command("chirp-bridge", s) for s, _ in ic.OSES}


def test_commands_fit_each_system(ic):
    for name, c in ic.IMAGES.items():
        for system, _ in ic.OSES:
            cmd = ic.command(name, system)
            assert "/mnt/user" not in cmd and cmd.endswith(f"joshsalvi/{c['image']}:latest")
            if system != "linux":
                assert "--network host" not in cmd and " -v /" not in cmd
            assert (" `\n" in cmd) == (system == "windows") and ("openssl" in cmd) == (system != "windows" and "SECRET" in cmd)
            if "SECRET" in cmd:
                assert "CHIRP_AUTH_ENABLED=true" in cmd
