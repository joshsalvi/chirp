"""ourchirp.com website: one address per page, cache headers, llms files
for AI assistants, and robots.txt naming the AI crawlers."""
from types import SimpleNamespace


def _req(path, query=""):
    return SimpleNamespace(url=SimpleNamespace(path=path, query=query), headers={}, client=None)


def _site(tmp_path, monkeypatch):
    from app import main, website
    monkeypatch.setattr(website, "HOSTS_WEBSITE", True)
    for n in ("about.html", "apps.html", "setup.html", "index.html", "llms.txt", "docs.css"):
        (tmp_path / n).write_text("<html><title>x</title></html>" if n.endswith(".html") else "x")
    (tmp_path / "about-img").mkdir()
    (tmp_path / "about-img" / "a.jpg").write_bytes(b"jpg")
    return main


def test_html_twins_redirect_to_one_address(tmp_path, monkeypatch):
    main = _site(tmp_path, monkeypatch)
    for path, to in (("about.html", "/about"), ("apps.html", "/apps"), ("index.html", "/")):
        r = main.spa_response(path, _req("/" + path), tmp_path)
        assert r.status_code == 301 and r.headers["location"] == to
    r = main.spa_response("about.html", _req("/about.html", "ref=x"), tmp_path)
    assert r.headers["location"] == "/about?ref=x"


def test_cache_headers_and_llms_type(tmp_path, monkeypatch):
    main = _site(tmp_path, monkeypatch)
    assert main.spa_response("about", _req("/about"), tmp_path).headers["cache-control"] == "public, max-age=60"
    assert main.spa_response("setup.html", _req("/setup.html"), tmp_path).headers["cache-control"] == "public, max-age=60"
    assert "max-age=604800" in main.spa_response("about-img/a.jpg", _req("/about-img/a.jpg"), tmp_path).headers["cache-control"]
    assert "max-age=604800" in main.spa_response("docs.css", _req("/docs.css"), tmp_path).headers["cache-control"]
    r = main.spa_response("llms.txt", _req("/llms.txt"), tmp_path)
    assert r.media_type.startswith("text/markdown")


def test_app_pages_not_cached_or_redirected_elsewhere(tmp_path, monkeypatch):
    from app import main, website
    monkeypatch.setattr(website, "HOSTS_WEBSITE", False)
    (tmp_path / "index.html").write_text("<html></html>")
    r = main.spa_response("index.html", _req("/index.html"), tmp_path)
    assert r.status_code == 200 and "cache-control" not in r.headers


def test_robots_names_ai_crawlers(monkeypatch):
    from app import main, website
    monkeypatch.setattr(website, "HOSTS_WEBSITE", True)
    body = main._crawler_file("robots.txt").body.decode()
    group = body.split("\n\n")[0]
    for bot in ("User-agent: *", "User-agent: OAI-SearchBot", "User-agent: Claude-SearchBot", "User-agent: PerplexityBot"):
        assert bot in group
    assert "Allow: /llms.txt" in group and "Allow: /sitemap.xml" in group and "Allow: /testflight.html" in group and group.rstrip().endswith("Disallow: /")
    assert "llms.txt" in body.split("\n\n", 1)[1]
    monkeypatch.setattr(website, "HOSTS_WEBSITE", False)
    assert main._crawler_file("robots.txt").body.decode() == "User-agent: *\nDisallow: /\n"


def test_llms_files_generated():
    import os
    pub = os.path.join(os.path.dirname(__file__), "..", "frontend", "public")
    short = open(os.path.join(pub, "llms.txt")).read()
    full = open(os.path.join(pub, "llms-full.txt")).read()
    assert short.startswith("# Chirp Bird Monitor\n\n> ") and "https://ourchirp.com/testflight.html" in short
    assert full.count("Source: https://ourchirp.com/") == 18   # sitemap pages, the Learn pages included
    # The apps are out: no leftover App Store "coming soon" notes (Chirp Nest's page is allowed its own).
    assert not any(t in full for t in ("coming to the App Store", "app · coming soon", "app is coming soon"))


def test_indexnow_key_file_and_submit_once(tmp_path, monkeypatch):
    import json, os
    from app.website import indexnow
    pub = os.path.join(os.path.dirname(__file__), "..", "frontend", "public")
    assert open(os.path.join(pub, f"{indexnow.KEY}.txt")).read().strip() == indexnow.KEY
    sent = []
    monkeypatch.setattr(indexnow, "_state_path", lambda: str(tmp_path / "indexnow.json"))
    monkeypatch.setattr(indexnow, "submit", lambda urls, v: sent.append((v, urls)) or 202)
    indexnow.submit_if_new("1.0", ["https://ourchirp.com/about"])
    indexnow.submit_if_new("1.0", ["https://ourchirp.com/about"])        # same version: not again
    indexnow.submit_if_new("1.1", ["https://ourchirp.com/about"])
    assert [v for v, _ in sent] == ["1.0", "1.1"]
    assert json.load(open(tmp_path / "indexnow.json"))["version"] == "1.1"


def test_robots_allows_indexnow_key(monkeypatch):
    from app import main, website
    from app.website.indexnow import KEY
    monkeypatch.setattr(website, "HOSTS_WEBSITE", True)
    assert f"Allow: /{KEY}.txt" in main._crawler_file("robots.txt").body.decode()


def test_home_page_says_what_chirp_is_without_javascript(tmp_path):
    import re
    from app import website as w
    f = tmp_path / "index.html"
    f.write_text('<html><head><title>x</title></head><body><div id="root"></div></body></html>')
    html = w.root_page(f)
    text = re.search(r"<noscript>(.*?)</noscript>", html, re.S).group(1)
    assert "bird-sound monitoring" in text and html.count('<div id="root">') == 1
    pages = {p.strip("/") for p in re.findall(r'href="(/[^"]*)"', text)}
    assert pages - {"llms.txt"} <= set(w.SITEMAP_PAGES)
