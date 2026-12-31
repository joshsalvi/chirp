"""The public website pages (ourchirp.com only) share one menu."""
import re
from pathlib import Path

import pytest

PUB = Path(__file__).parents[1] / "frontend" / "public"
PAGES = ("about", "features", "compare", "apps", "setup", "guide", "support", "troubleshooting", "testflight", "nest", "privacy", "learn",
         *(f"learn/{f.stem}" for f in sorted((PUB / "learn").glob("*.html"))))
pytestmark = pytest.mark.skipif(not (PUB / "about.html").exists(), reason="public build has no website pages")


@pytest.mark.parametrize("page", PAGES)
def test_one_shared_menu(page):
    s = (PUB / f"{page}.html").read_text()
    assert s.count('class="sitenav') == 1
    assert "<nav" not in s
    drop = re.search(r'<div class="drop">(.*?)</div>', s, re.S).group(1)
    for href in re.findall(r'href="/([a-z]+(?:\.html)?)"', drop):
        if href == "demo":
            continue
        href = href if href.endswith(".html") else href + ".html"
        assert (PUB / href).exists(), href


def test_about_links_reach_something():
    s = (PUB / "about.html").read_text()
    ids = set(re.findall(r'\bid="([^"]+)"', s))
    assert {h for h in re.findall(r'href="#([^"]+)"', s)} <= ids
