"""
What only ourchirp.com runs. Other servers, Unraid and Docker Hub included,
are built without it (Dockerfile, CHIRP_WEBSITE build argument):

  - the website pages: about, guides, support, privacy (frontend/public);
    other servers redirect those addresses to ourchirp.com
  - hosted-site requests from the About page (site_requests.py)
  - the push relay other servers send iPhone notifications through
    (push_relay.py)
  - site traffic counts (traffic.py)
  - bird picture packs for Chirp Live (live_pack.py)
  - their Global Admin tabs (frontend/src/website/)

This file is kept in every build; the modules next to it are not.
chirp-server has the flags part only (app/website.py).
"""
import os
import re
import time

HOSTS_WEBSITE = os.environ.get("CHIRP_WEBSITE", "0") == "1"
WEBSITE_URL = "https://ourchirp.com"
# Public pages, in sitemap order (sitemap.xml, robots.txt, IndexNow).
LEARN_PAGES = ["learn", "learn/backyard-bird-listening-station", "learn/identify-birds-by-sound", "learn/bird-spectrograms",
               "learn/owls-and-night-migration", "learn/self-hosted-birdnet", "learn/backyard-bird-records"]
SITEMAP_PAGES = ["about", "features.html", "compare.html", "apps", "setup.html", *LEARN_PAGES, "guide.html", "troubleshooting.html", "support.html",
                 "testflight.html", "nest.html", "privacy.html"]
WEBSITE_PAGES = {"about", "about.html", "apps", "apps.html", "features.html", "compare.html", "setup.html", "guide.html", "troubleshooting.html", "support.html", "testflight.html",
                 "privacy.html", "nest.html", "docs.css", "site.js", "learn.html", *LEARN_PAGES, *(p + ".html" for p in LEARN_PAGES)}


def clean_path(path: str):
    """The address without doubled slashes (//about -> /about), or None if it's
    fine. Quoted, so a backslash can't turn it into another site's address."""
    if "//" not in path:
        return None
    from urllib.parse import quote
    return quote(re.sub(r"/{2,}", "/", path), safe="/~!$&'()*+,;=:@")


def website_page(path: str) -> bool:
    path = path.strip("/")
    return path in WEBSITE_PAGES or path.startswith("about-img/")


# Short addresses people type or link to: one permanent address per page.
PRETTY = {"features", "compare", "setup", "guide", "troubleshooting", "support", "testflight", "privacy", "nest"}


def pretty_redirect(path: str):
    """/guide → /guide.html (301) on ourchirp.com, so search engines see one
    address per page instead of the guide and an app page at /guide."""
    if not HOSTS_WEBSITE:
        return None
    p = path.strip("/")
    if p in PRETTY:
        return f"/{p}.html"
    return f"/{p}" if path.endswith("/") and p in SITEMAP_PAGES else None   # /about/ → /about


# The app page at ourchirp.com/ is the sign-in screen. For search engines
# and link previews it points to the About page, which describes Chirp.
ROOT_HEAD = (
    '<link rel="canonical" href="https://ourchirp.com/about" />\n'
    '  <meta property="og:type" content="website" />\n'
    '  <meta property="og:site_name" content="Chirp Bird Monitor" />\n'
    '  <meta property="og:url" content="https://ourchirp.com/about" />\n'
    '  <meta property="og:title" content="Chirp Bird Monitor: backyard bird identification by sound" />\n'
    '  <meta property="og:description" content="A station in your yard records bird calls, BirdNET names each bird, '
    'and the Chirp app shows what it heard." />\n'
    '  <meta property="og:image" content="https://ourchirp.com/about-img/0-dashboard.jpg" />\n'
    '  <meta name="twitter:card" content="summary_large_image" />\n'
    '  <meta name="apple-itunes-app" content="app-id=6820995435" />\n'
    # The name search engines show for the site is read from this page.
    '  <script type="application/ld+json">{"@context":"https://schema.org","@type":"WebSite","name":"Chirp Bird Monitor",'
    '"alternateName":["Chirp","OurChirp","ourchirp.com"],"url":"https://ourchirp.com/"}</script>\n'
)
# Read by anything that doesn't run JavaScript, most AI assistants included:
# without it the page is only the word "Chirp". Browsers never show it.
ROOT_TEXT = """<noscript><main style="position:relative;z-index:10000;max-width:640px;margin:0 auto;padding:24px;background:#0a160c;color:#f5efe6">
<h1>Chirp Bird Monitor: backyard bird identification by sound</h1>
<p>Chirp is a bird-sound monitoring system for your yard. A small listening station (a Raspberry Pi with a USB microphone) records bird calls around the clock, BirdNET names each bird, and the Chirp apps for iPhone, iPad, Apple Watch, Apple TV and the web show what was heard. Run your own server with Docker or Unraid, or use a hosted site. Free for personal use.</p>
<ul>
<li><a href="/about">About Chirp</a></li>
<li><a href="/features.html">Features</a></li>
<li><a href="/compare.html">Chirp next to BirdNET-Pi, BirdWeather PUC, BirdNET-Go and Haikubox</a></li>
<li><a href="/setup.html">Setup: station, server and app</a></li>
<li><a href="/apps">Apps</a></li>
<li><a href="/learn">Guides: building a station, identifying birds by sound, owls, self-hosting</a></li>
<li><a href="/llms.txt">Site summary for AI assistants</a></li>
<li><a href="https://github.com/joshsalvi/chirp">Code on GitHub</a></li>
</ul>
<p>The app itself needs JavaScript.</p>
</main></noscript>
"""
_root_page = {}


def root_page(index_path) -> str:
    """index.html with ROOT_HEAD added, read once per file version."""
    import os as _os
    key = (str(index_path), _os.path.getmtime(index_path))
    if key not in _root_page:
        html = open(index_path, encoding="utf-8").read()
        _root_page.clear()
        html = html.replace("</title>", "</title>\n  " + ROOT_HEAD.rstrip("\n"), 1)
        _root_page[key] = html.replace('<div id="root">', ROOT_TEXT + '<div id="root">', 1)
    return _root_page[key]


CANONICAL_HOST = "ourchirp.com"
_WWW = "www." + CANONICAL_HOST


DEMO_START = f"https://{CANONICAL_HOST}/login?demo=1"   # Login.jsx starts the demo on ?demo=1


def demo_redirect(host: str, method: str, path: str):
    """ourchirp.com/demo → the demo's start page. demo.ourchirp.com serves
    the app itself; index.html starts the demo there for anyone not signed
    in, and Exit demo leaves for ourchirp.com (App.jsx)."""
    if method not in ("GET", "HEAD") or path.startswith("/api/"):
        return None
    if path.rstrip("/") == "/demo":
        return "/login?demo=1"
    return None


def www_redirect(host: str, method: str, path: str, query: str = ""):
    """The ourchirp.com address for a page asked for at www.ourchirp.com, or
    None. API calls and websockets stay on www: the apps and stations that
    use it would lose their sign-in or upload body on a redirect."""
    if (host or "").split(":")[0].lower() != _WWW or method not in ("GET", "HEAD"):
        return None
    if path.startswith("/api/") or path.startswith("/ws"):
        return None
    return f"https://{CANONICAL_HOST}{path}" + (f"?{query}" if query else "")


def https_redirect(headers, method: str, path: str, query: str = ""):
    """The https:// address for a page Cloudflare received over plain http
    (CF-Visitor says so), or None. Like www, API calls are left alone."""
    visitor = (headers.get("cf-visitor") or "").replace(" ", "")
    if '"scheme":"http"' not in visitor or method not in ("GET", "HEAD"):
        return None
    if path.startswith("/api/") or path.startswith("/ws"):
        return None
    return f"https://{CANONICAL_HOST}{path}" + (f"?{query}" if query else "")


class _BodyTimer:
    """Notes when a request's body has fully arrived, so the traffic timings
    measure the server and not a station's upload speed."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def timed():
            m = await receive()
            if m["type"] == "http.request" and not m.get("more_body"):
                scope.setdefault("chirp_body_at", time.perf_counter())
            return m
        await self.app(scope, timed, send)


def mount(app):
    """Adds the ourchirp.com-only routes and traffic counting (main.py)."""
    if not HOSTS_WEBSITE:
        return
    from . import live_pack, push_relay, site_requests, traffic
    app.include_router(site_requests.router, prefix="/api/v1/site-requests", tags=["site-requests"])
    app.include_router(site_requests.admin_router, prefix="/api/v1/admin/site-requests", tags=["admin"])
    app.include_router(push_relay.router, prefix="/api/v1/push-relay", tags=["push-relay"])
    app.include_router(push_relay.admin_router, prefix="/api/v1/admin/relay-servers", tags=["admin"])
    app.include_router(traffic.admin_router, prefix="/api/v1/admin/traffic", tags=["admin"])
    app.include_router(traffic.events_router, prefix="/api/v1/site-events", tags=["site-events"])
    app.include_router(live_pack.router, prefix="/api/v1/live-pack", tags=["live-pack"])
    import threading
    t = threading.Timer(120, live_pack.start_background_fill)   # after startup settles
    t.daemon = True
    t.start()

    from . import monitor
    monitor.start()

    # IndexNow: tell participating search engines about the pages after each release.
    try:
        from ..config import settings
        from . import indexnow
        indexnow.start(settings.app_version, [f"{WEBSITE_URL}/{p}" for p in SITEMAP_PAGES])
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning("IndexNow not started: %s", e)

    @app.middleware("http")
    async def _www_to_apex(request, call_next):
        demo = demo_redirect(request.headers.get("host", ""), request.method, request.url.path)
        if demo:
            from fastapi.responses import RedirectResponse
            return RedirectResponse(demo, status_code=302)
        target = www_redirect(request.headers.get("host", ""), request.method, request.url.path, request.url.query)
        if not target:
            target = https_redirect(request.headers, request.method, request.url.path, request.url.query)
        if target:
            from fastapi.responses import RedirectResponse
            return RedirectResponse(target, status_code=301)
        return await call_next(request)

    @app.middleware("http")
    async def _count_traffic(request, call_next):
        # Counts every request after it's answered (counts only, no addresses kept).
        t0 = time.perf_counter()
        response = await call_next(request)
        try:
            from ..api.auth import client_address
            # Time to the response headers; size from Content-Length (streamed
            # audio without one isn't counted).
            size = response.headers.get("content-length")
            traffic.record(request.method, request.url.path, response.status_code, request.headers,
                           client_address(request),
                           ms=(time.perf_counter() - max(t0, request.scope.get("chirp_body_at", t0))) * 1000,
                           nbytes=int(size) if size and size.isdigit() else None)
        except Exception:
            pass
        return response

    app.add_middleware(_BodyTimer)   # last added = outermost
