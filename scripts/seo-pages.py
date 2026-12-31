#!/usr/bin/env python3
"""Search and sharing tags for the ourchirp.com website pages
(frontend/public/*.html): title, description, canonical address, Open Graph
and Twitter cards, structured data, App Store links written into the page,
and image sizes and alt text. Safe to run again: it replaces what it wrote.

    python3 scripts/seo-pages.py chirp-server-instances/frontend/public
"""
import json
import os
import re
import sys

from PIL import Image

SITE = "https://ourchirp.com"
NAME = "Chirp Bird Monitor"          # the project and site; the iPhone app is "Chirp: Bird Call Detector"
ALSO = ["Chirp", "OurChirp", "ourchirp.com"]
STORE = {
    "chirp": "https://apps.apple.com/us/app/chirp-bird-call-detector/id6820995435",
    "tv": "https://apps.apple.com/us/app/chirp-bird-call-detector/id6820995435?platform=appleTV",
    "live": "https://apps.apple.com/us/app/chirp-live-bird-sound-id/id6827668744",
    "lite": "https://apps.apple.com/us/app/chirp-lite-backyard-birds/id6830263635",
}
SHARE_IMG = f"{SITE}/about-img/18-standard.jpg"

PAGES = {
    "about.html": dict(
        url=f"{SITE}/about",
        title="Chirp Bird Monitor: backyard bird identification by sound",
        desc="Chirp listens to your yard around the clock, names the birds it hears and keeps the "
             "recordings. Free, on our server or yours, with apps for iPhone, Watch, TV and the web.",
        image=f"{SITE}/about-img/0-dashboard.jpg"),
    "apps.html": dict(
        url=f"{SITE}/apps",
        title="Chirp apps for iPhone, iPad, Apple Watch and Apple TV",
        desc="Chirp for iPhone, iPad, Apple Watch and Apple TV, Chirp Lite for the whole family, "
             "and Chirp Live for naming birds by sound anywhere you walk.",
        image=SHARE_IMG),
    "setup.html": dict(
        url=f"{SITE}/setup.html",
        title="Set up Chirp: Raspberry Pi bird listening station, server and app",
        desc="Step-by-step setup for a Chirp listening station on a Raspberry Pi, a Chirp server and the Chirp app.",
        image=SHARE_IMG, crumb="Set up"),
    "guide.html": dict(
        url=f"{SITE}/guide.html",
        title="Chirp user guide: dashboard, recordings, life list and alerts",
        desc="How to find your way around Chirp: the dashboard, recordings and spectrograms, your life list, "
             "alerts, integrations and settings.",
        image=SHARE_IMG, crumb="User guide"),
    "troubleshooting.html": dict(
        url=f"{SITE}/troubleshooting.html",
        title="Chirp troubleshooting: app, station and detection fixes",
        desc="Fixes for common Chirp problems: the app, notifications, Apple Watch, stations, detections "
             "and running your own server.",
        image=SHARE_IMG, crumb="Troubleshooting"),
    "support.html": dict(
        url=f"{SITE}/support.html",
        title="Chirp support: questions, problems and ideas",
        desc="Get help with Chirp: ask a question, report a problem or suggest an idea for the Chirp apps and stations.",
        image=SHARE_IMG, crumb="Support"),
    "features.html": dict(
        url=f"{SITE}/features.html",
        title="Chirp features: listening, recordings, apps and integrations",
        desc="Everything Chirp does: 24/7 stations, 9,500+ species, night flight calls, bird profiles, "
             "iPhone, Watch and TV apps, Home Assistant, Grafana and more.",
        image=f"{SITE}/about-img/0-dashboard.jpg", crumb="Features"),
    "compare.html": dict(
        url=f"{SITE}/compare.html",
        title="Chirp vs BirdNET-Pi, BirdWeather, BirdNET-Go and Haikubox",
        desc="Compare Chirp with BirdNET-Pi, BirdWeather PUC, BirdNET-Go and Haikubox: species, night calls, apps, Home Assistant, iNaturalist, eBird, cost and data control.",
        image=SHARE_IMG, crumb="Compare"),
    "nest.html": dict(
        url=f"{SITE}/nest.html",
        title="Chirp Nest: an all-in-one outdoor listening station (coming soon)",
        desc="A weatherproof birdhouse with no door that listens for birds day and night, all year. "
             "Two versions: birds, or birds and bats. Join the waitlist.",
        image=f"{SITE}/about-img/nest-hero.jpg", crumb="Chirp Nest"),
    "testflight.html": dict(
        url=f"{SITE}/testflight.html",
        title="Test Chirp apps early with TestFlight",
        desc="Try new versions of the Chirp apps for iPhone, iPad, Apple Watch and Apple TV before they reach the App Store.",
        image=SHARE_IMG, crumb="TestFlight"),
    "privacy.html": dict(
        url=f"{SITE}/privacy.html",
        title="Chirp privacy policy: what's stored and who sees it",
        desc="What Chirp, Chirp Lite and Chirp Live store, where it's kept and who can see it. No ads, no tracking, no data sales.",
        image=SHARE_IMG, crumb="Privacy"),
}

# The Learn pages carry their titles in scripts/learn-pages.py.
import importlib.util as _iu
_spec = _iu.spec_from_file_location("learn_pages", os.path.join(os.path.dirname(os.path.abspath(__file__)), "learn-pages.py"))
_learn = _iu.module_from_spec(_spec); _spec.loader.exec_module(_learn)
PAGES["learn.html"] = dict(
    url=f"{SITE}/learn",
    title="Learn about birds by ear: stations, spectrograms, owls and more",
    desc="Plain guides to listening for birds: build a backyard station, identify birds by sound, read "
         "spectrograms, record owls and night migrants, and run BirdNET on your own server.",
    image=SHARE_IMG, crumb="Learn")
for _name, _m in _learn.META.items():
    PAGES[_name] = dict(url=f"{SITE}/learn/{_m['slug']}", title=_m["title"], desc=_m["desc"], date=_m["date"],
                        image=f"{SITE}/about-img/{_m['image']}.jpg", crumb=_m["title"], parent=("Learn", f"{SITE}/learn"))

APP = lambda name, url, desc, os_="iOS, iPadOS", extra=None: {
    "@type": "MobileApplication", "name": name, "url": url, "description": desc,
    "operatingSystem": os_, "applicationCategory": "ReferenceApplication",
    "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
    "publisher": {"@type": "Person", "name": "Joshua Salvi"}, **(extra or {})}


def faq(html, limit=40):
    """FAQPage from the page's <details><summary>question</summary>answer</details>."""
    items = []
    html = re.sub(r"<!-- site-nav \(.*?<!-- /site-nav -->", "", html, flags=re.S)   # its Menu isn't a question
    for q, raw in re.findall(r"<details(?![^>]*more-features)[^>]*>\s*<summary[^>]*>(.*?)</summary>(.*?)</details>", html, flags=re.S):
        q = re.sub(r"<[^>]+>", "", q).strip()
        a = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", raw)).strip()
        a = re.sub(r"\s*↗", "", re.sub(r" ([.,;:!?])", r"\1", a))
        if q and a and "<form" not in raw:   # the request form isn't a question
            items.append({"@type": "Question", "name": q[:200],
                          "acceptedAnswer": {"@type": "Answer", "text": a[:700]}})
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": items[:limit]} if items else None


ORG = {"@context": "https://schema.org", "@type": "Organization", "name": NAME, "alternateName": ALSO, "url": SITE + "/about",
       "logo": SITE + "/icon-512.png",
       "founder": {"@type": "Person", "name": "Joshua Salvi"},
       "sameAs": [STORE["chirp"], STORE["live"], STORE["lite"], "https://github.com/joshsalvi/chirp"]}


def howto(html, page):
    """HowTo from the numbered sections ("1 · What you need …") and the
    text under each, for the setup guide."""
    steps = []
    for anchor, title, body in re.findall(
            r'<h2 id="([^"]+)">\s*\d+\s*·\s*(.*?)</h2>(.*?)(?=<h2 |</main>)', html, flags=re.S):
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style)\b.*?</\1>", "", body, flags=re.S))).strip()
        steps.append({"@type": "HowToStep", "name": re.sub(r"<[^>]+>", "", title).strip(),
                      "url": f"{page['url']}#{anchor}", "text": text[:500]})
    if len(steps) < 2:
        return None
    return {"@context": "https://schema.org", "@type": "HowTo", "name": "Build and set up a Chirp bird-sound station",
            "description": page["desc"], "step": steps,
            "tool": [{"@type": "HowToTool", "name": n} for n in ("Raspberry Pi 5", "USB microphone", "microSD card")]}


def page_text(html):
    """Readable text of a page, headings marked with #, for llms-full.txt."""
    body = html[html.find("<main"):] if "<main" in html else html[html.find("<body"):]
    body = re.sub(r"<(script|style|svg|form|nav|footer)\b.*?</\1>", " ", body, flags=re.S)
    body = re.sub(r"<(a|span|div|p|li)\b[^>]*\shidden\b[^>]*>.*?</\1>", " ", body, flags=re.S)   # "Coming soon" and the like
    body = re.sub(r"<h([1-3])[^>]*>(.*?)</h\1>", lambda m: "\n\n" + "#" * int(m.group(1)) + " " + m.group(2) + "\n", body, flags=re.S)
    body = re.sub(r"<summary[^>]*>(.*?)</summary>", r"\n\n**\1**\n", body, flags=re.S)
    body = re.sub(r"<li[^>]*>", "\n- ", body)
    body = re.sub(r"<(p|div|tr|br|details)[^>]*>", "\n", body)
    body = re.sub(r"<[^>]+>", "", body)
    import html as _h
    body = _h.unescape(body)
    lines = [re.sub(r"[ \t]+", " ", l).strip() for l in body.split("\n")]
    out, blank = [], False
    for l in lines:
        if not l:
            if not blank and out:
                out.append("")
            blank = True
        else:
            out.append(l); blank = False
    return "\n".join(out).strip()


LLMS_INTRO = """# Chirp Bird Monitor

> Chirp Bird Monitor (Chirp for short, ourchirp.com) is a bird-sound monitoring system for your yard. A small listening station (a Raspberry Pi with a USB microphone) records bird calls around the clock, BirdNET names each bird, and the Chirp apps show what was heard: recordings with spectrograms, a self-building life list, species profiles and alerts for new birds. Free apps for iPhone, iPad, Apple Watch and Apple TV, plus Chirp Lite (simple, family view) and Chirp Live (names birds through the iPhone's microphone on a walk, no station or account needed). Run your own server with Docker (Unraid app, one-container images), or use the hosted site at ourchirp.com; either way the recordings and data stay under the owner's control. It connects to a lot: MQTT with Home Assistant discovery, Prometheus and Grafana, an OBS overlay, species names in 43 languages, BirdWeather, eBird and iNaturalist, and home cameras as stations.

- Made by Joshua Salvi. Free for personal use; code at https://github.com/joshsalvi/chirp (PolyForm Noncommercial 1.0.0).
- Try a read-only demo of a real yard: https://ourchirp.com/demo
- Chirp on the App Store: {chirp}
- Chirp Live on the App Store: {live}
- Chirp Lite on the App Store: {lite}
"""


# The same facts as features.html and compare.html (scripts/feature-pages.py).
LLMS_FACTS = """## Key facts

- Cost: free for personal use, plus the parts for a do-it-yourself station. No subscription.
- Hears: 9,500+ species by name (10,000+ with Perch), reported only where they occur, 82 kinds of night flight call, and bats with an ultrasonic microphone.
- AI models: BirdNET v3 (default), BirdNET 2.4 or Google Perch v2 for birds; Nighthawk for night flight calls.
- Listens with: a Raspberry Pi 5 and a USB microphone, home cameras and network microphones, or the phone in your hand (Chirp Live).
- Apps: iPhone, iPad, Apple Watch, Apple TV and any web browser. There is no Android app; Android phones use the web app.
- Server: Docker images joshsalvi/chirp, joshsalvi/chirp-aio (with the camera bridge) and joshsalvi/chirp-aio-full (also Grafana, Prometheus and remote access), all in Unraid Community Apps. Or ask for a hosted site at ourchirp.com.
- Connects to: Home Assistant (MQTT discovery), Prometheus and Grafana, OBS, BirdWeather, BirdNET-Go, eBird, iNaturalist, Bird Buddy and Haikubox.
- Similar projects: BirdNET-Pi, BirdNET-Go, BirdWeather PUC and Haikubox. Side by side: https://ourchirp.com/compare.html
"""


def write_llms(folder):
    """llms.txt (the site in brief, for AI assistants) and llms-full.txt
    (every public page's text), from the same pages as the sitemap."""
    order = ["about.html", "features.html", "compare.html", "apps.html", "setup.html", "learn.html", *_learn.META, "guide.html", "troubleshooting.html",
             "testflight.html", "nest.html", "support.html", "privacy.html"]
    short = [LLMS_INTRO.format(**STORE), LLMS_FACTS, "## Pages", ""]
    full = [LLMS_INTRO.format(**STORE), LLMS_FACTS]
    for name in order:
        page = PAGES.get(name)
        if not page:
            continue
        html = open(os.path.join(folder, name), encoding="utf-8").read()
        short.append(f"- [{page['title']}]({page['url']}): {page['desc']}")
        full += ["", "---", "", f"Source: {page['url']}", "", page_text(html)]
    short += ["", "## Optional", "", f"- [Full text of every page]({SITE}/llms-full.txt)",
              f"- [Sitemap]({SITE}/sitemap.xml)", ""]
    open(os.path.join(folder, "llms.txt"), "w", encoding="utf-8").write("\n".join(short))
    open(os.path.join(folder, "llms-full.txt"), "w", encoding="utf-8").write("\n".join(full) + "\n")
    print("ok llms.txt, llms-full.txt")


def structured(name, page, html=""):
    extra = [x for x in [faq(html), howto(html, page) if name == "setup.html" else None] if x]
    if name == "about.html":
        return extra + [ORG,
            {"@context": "https://schema.org", "@type": "WebSite", "name": NAME, "alternateName": ALSO, "url": SITE + "/"},
            {"@context": "https://schema.org", **APP(
                "Chirp: Bird Call Detector", STORE["chirp"],
                "Bird-sound monitoring for your yard: a listening station records calls, BirdNET identifies "
                "them, and the app shows every bird with photos, spectrograms and a self-building life list.",
                "iOS, iPadOS, watchOS, tvOS", {"image": page["image"], "sameAs": [SITE + "/about"]})},
        ]
    if name == "apps.html":
        return extra + [{"@context": "https://schema.org", "@graph": [
            APP("Chirp: Bird Call Detector", STORE["chirp"],
                "Your yard's birds, recordings, life list and alerts from your Chirp station.",
                "iOS, iPadOS, watchOS, tvOS"),
            APP("Chirp Lite: Backyard Birds", STORE["lite"],
                "A simple, family-friendly view of the birds at your Chirp site."),
            APP("Chirp Live: Bird Sound ID", STORE["live"],
                "Names birds by sound through your iPhone's microphone, anywhere you walk."),
        ]}]
    trail = [("Chirp", SITE + "/about")] + ([page["parent"]] if "parent" in page else []) + [(page["crumb"], page["url"])]
    if "date" in page:
        me = {"@type": "Person", "name": "Joshua Salvi"}
        extra.append({"@context": "https://schema.org", "@type": "Article", "headline": page["title"],
                      "description": page["desc"], "image": [page["image"]], "datePublished": page["date"],
                      "dateModified": page["date"], "author": me, "mainEntityOfPage": page["url"],
                      "publisher": {"@type": "Organization", "name": NAME, "logo": {"@type": "ImageObject", "url": SITE + "/icon-512.png"}}})
    return extra + [{"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": n, "item": u} for i, (n, u) in enumerate(trail, 1)]}]


def esc(s):
    return s.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")


def head_block(name, page, html=""):
    t, d = esc(page["title"]), esc(page["desc"])
    tags = [
        f'<meta name="description" content="{d}">',
        f'<link rel="canonical" href="{page["url"]}">',
        f'<meta property="og:type" content="{"article" if "date" in page else "website"}">',
        '<meta property="og:site_name" content="Chirp Bird Monitor">',
        f'<meta property="og:url" content="{page["url"]}">',
        f'<meta property="og:title" content="{t}">',
        f'<meta property="og:description" content="{d}">',
        f'<meta property="og:image" content="{page["image"]}">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{t}">',
        f'<meta name="twitter:description" content="{d}">',
        f'<meta name="twitter:image" content="{page["image"]}">',
        '<meta name="apple-itunes-app" content="app-id=6820995435">',
        # width/height on images reserve their space while loading; this
        # keeps their height following the page's CSS widths (zero
        # specificity, so any page rule still wins).
        '<style>:where(img[width][height]){height:auto}</style>',
    ]
    for data in structured(name, page, html):
        tags.append('<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "</script>")
    return "<!-- seo (scripts/seo-pages.py) -->\n" + "\n".join(tags) + "\n<!-- /seo -->\n"


def size_of(folder, src):
    path = os.path.join(folder, src.split("?")[0].lstrip("/"))
    if not os.path.isfile(path):
        return None
    if path.endswith(".svg"):
        m = re.search(r'viewBox="[\d.\-]+ [\d.\-]+ ([\d.]+) ([\d.]+)"', open(path).read(3000))
        return (round(float(m.group(1))), round(float(m.group(2)))) if m else None
    with Image.open(path) as im:
        return im.size


def fix_images(folder, html):
    def one(m):
        tag = m.group(0)
        src = re.search(r'src="([^"]+)"', tag)
        if not src or src.group(1).startswith(("http", "data:")):
            return tag
        # Not in the Apps cards' fixed-height frames, whose layout relies on
        # the image's own size.
        framed = re.search(r'class="shot shot-(?:phone|watch|tv)"[^>]*>\s*$', html[max(0, m.start() - 120):m.start()])
        if "width=" not in tag and not framed:
            wh = size_of(folder, src.group(1))
            if wh:
                tag = tag.replace("<img ", f'<img width="{wh[0]}" height="{wh[1]}" ', 1)
        if 'alt=""' in tag and "about-img/" in src.group(1):
            cap = re.search(r"^\s*(?:</[^>]+>\s*)*<figcaption[^>]*>(.*?)</figcaption>", html[m.end():m.end() + 400], re.S)
            if cap:
                text = " ".join(re.sub(r"<[^>]+>", " ", cap.group(1)).split())
                if text:
                    tag = tag.replace('alt=""', f'alt="Chirp app: {esc(text)}"', 1)
        return tag
    return re.sub(r"<img [^>]*>", one, html)


def store_links(html):
    """Write the App Store addresses into the page (site.js used to fill
    them in), so links work without JavaScript and search engines see them."""
    html = re.sub(r'(<a [^>]*data-appstore(?:-badge)?\b[^>]*?)href="#"', rf'\1href="{STORE["chirp"]}"', html)
    html = re.sub(r'(<a [^>]*data-livestore\b[^>]*?)href="#"', rf'\1href="{STORE["live"]}"', html)
    html = re.sub(r'(<a [^>]*data-litestore\b[^>]*?)href="#"', rf'\1href="{STORE["lite"]}"', html)
    html = re.sub(r'(<a [^>]*data-tvstore\b[^>]*?)href="#"', rf'\1href="{STORE["tv"]}"', html)
    html = re.sub(r'(<a [^>]*data-appstore\b[^>]*?) hidden\b', r"\1", html)
    html = re.sub(r'(<[a-z]+ [^>]*data-appstore-soon\b)(?![^>]*\bhidden\b)', r"\1 hidden", html)
    return html


def main(folder):
    for name, page in PAGES.items():
        path = os.path.join(folder, name)
        html = open(path, encoding="utf-8").read()
        html = re.sub(r"<!-- seo \(scripts/seo-pages.py\) -->.*?<!-- /seo -->\n", "", html, flags=re.S)
        # Old single tags the block replaces.
        html = re.sub(r'<meta name="description"[^>]*>\n?', "", html)
        html = re.sub(r'<meta property="og:[a-z_]+"[^>]*>\n?', "", html)
        html = re.sub(r'<link rel="canonical"[^>]*>\n?', "", html)
        html = re.sub(r"<title>.*?</title>", f"<title>{esc(page['title'])}</title>", html, count=1, flags=re.S)
        html = html.replace("</title>", "</title>\n" + head_block(name, page, html).rstrip("\n"), 1)
        html = fix_images(folder, html)
        html = store_links(html)
        open(path, "w", encoding="utf-8").write(html)
        print("ok", name)
    write_llms(folder)


if __name__ == "__main__":
    main(sys.argv[1])
