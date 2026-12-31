"""Public pages work at any address: links start with "/" and lead somewhere,
and a doubled slash is corrected (ourchirp.com//about had no pictures)."""
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import website
from app.main import app

PUBLIC = Path(__file__).resolve().parents[1] / "frontend" / "public"
PAGES = sorted([*PUBLIC.glob("*.html"), *PUBLIC.glob("learn/*.html")])
APP_PATHS = {"login", "demo", ""}


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_links_start_at_the_root_and_exist(page):
    html = re.sub(r"<script\b.*?</script>", "", page.read_text(encoding="utf-8"), flags=re.S)
    for url in re.findall(r'\s(?:href|src|poster)="([^"]+)"', html):
        if re.match(r"#|\?|[a-zA-Z][a-zA-Z0-9+.-]*:", url):
            continue
        assert url.startswith("/") and not url.startswith("//"), f"{page.name}: {url}"
        path = re.split(r"[?#]", url)[0].strip("/")
        if path in APP_PATHS:
            continue
        assert (PUBLIC / path).is_file() or (PUBLIC / f"{path}.html").is_file(), f"{page.name}: {url} doesn't exist"


@pytest.mark.parametrize("asked,sent", [
    ("//about", "/about"), ("//about-img/18-standard.webp?v=1", "/about-img/18-standard.webp?v=1"),
    ("///", "/"), ("/learn//bird-spectrograms", "/learn/bird-spectrograms"),
    ("//example.com/x", "/example.com/x"), ("//%5Cexample.com", "/%5Cexample.com")])
def test_doubled_slashes_are_corrected(asked, sent):
    r = TestClient(app).get("http://testserver" + asked, follow_redirects=False)
    assert r.status_code == 301 and r.headers["location"] == sent


def test_posts_with_doubled_slashes_are_left_alone():
    assert TestClient(app).post("http://testserver//api/v1/x", follow_redirects=False).status_code != 301


def test_one_address_per_page(monkeypatch):
    monkeypatch.setattr(website, "HOSTS_WEBSITE", True)
    assert website.pretty_redirect("/about/") == "/about"
    assert website.pretty_redirect("/learn/bird-spectrograms/") == "/learn/bird-spectrograms"
    assert website.pretty_redirect("/guide/") == "/guide.html"
    assert website.pretty_redirect("/about") is None and website.pretty_redirect("/") is None
