#!/usr/bin/env python3
"""Builds features.html and compare.html for ourchirp.com.

    python3 scripts/feature-pages.py chirp-server-instances/frontend/public

Edit FEATURES / COMPARE here, re-run, then run scripts/seo-pages.py so the
pages get their meta tags, structured data and sitemap entries.
"""
import html
import os
import sys
from PIL import Image

PUB = sys.argv[1] if len(sys.argv) > 1 else "chirp-server-instances/frontend/public"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V = open(os.path.join(ROOT, "chirp-server-instances", "VERSION")).read().strip()

# (group id, eyebrow, heading, [(title, text, image stem or None, alt)])
FEATURES = [
    ("listen", "Listening", "Hears birds day and night", [
        ("24/7 listening stations", "A Raspberry Pi and a USB microphone in your yard listen around the clock and send each bird call to your Chirp server. Google Coral is optional for faster on-device naming.", "15-devices", "Devices page listing stations online"),
        ("9,500+ species, and a choice of AI models", "Every recording gets a second, more careful look on the server with BirdNET v3, using your location and the date, so names are right more often. Prefer another model? Switch to Google Perch v2 or BirdNET 2.4.", "17-recording-top", "A recording with its detected birds"),
        ("Night flight calls", "Migrating birds call as they fly over at night. Chirp's Nighthawk option finds those short calls and names 82 species or their group.", "9-night-flight", "Night flight calls page"),
        ("Owls and low calls", "Deep hoots and drumming show up clearly, with a low-pitch view made for owls, grouse and woodpeckers.", "16-owl-low-pitch", "Low-pitch spectrogram of an owl"),
        ("Live Detect on your phone", "Hold up your phone and Chirp names birds as they sing. Birds it hears are kept in Recordings.", "8-live-detect", "Live Detect naming birds as they sing"),
        ("Listen live through any station", "Hear what a station hears right now, from anywhere, and watch names appear as birds call.", "live-listen", "Live listening through a station"),
        ("Chirp Live for walks", "A separate iPhone app for walks and trips: it names birds on the phone, anywhere in the world, and saves each walk as a session.", "live-sessions", "Chirp Live sessions list"),
        ("Bats (experimental)", "With an ultrasonic microphone, Chirp records bat echolocation and can suggest a species.", "12-spectrogram", "A spectrogram in Chirp"),
    ]),
    ("birds", "Your birds", "Everything it heard, organized", [
        ("A dashboard for today", "Who's singing now, today's species, busy hours and the latest recordings, in three styles you can switch between.", "0-dashboard", "Chirp dashboard"),
        ("Recordings with spectrograms", "Every call is saved with its audio and a spectrogram you can scrub through, with each bird marked where it sings.", "12-spectrogram", "Spectrogram with bird markers"),
        ("Recordings you can filter", "Search by bird, station, date or confidence, and add notes and labels.", "13-recordings", "Recordings list"),
        ("Life list", "Every species your stations have heard, with first and last dates and counts.", "3-life-list-v2", "Life list"),
        ("Bird profiles", "Photos, songs from Xeno-canto, facts from Wikipedia, eBird frequency for your area and range maps from three sources.", "4-bird-profile", "A bird profile page"),
        ("Field Guide for your area", "The birds expected where you live, month by month from eBird, marked with which ones your stations have already heard.", "feat-field-guide", "Field Guide for a town"),
        ("Statistics and diversity", "Activity by hour and month, species trends and diversity over time.", "statistics-v2", "Statistics page"),
        ("A daily journal", "A short written summary of each day in your yard, with the weather and the birds that stood out.", "10-journal", "Daily journal entry"),
        ("Daily digest", "Every species heard yesterday with counts, a best recording to play and activity by hour.", "feat-digest", "Daily digest"),
        ("Alerts that matter", "Push and email alerts for new species or birds you watch.", "6-notifications", "Notification settings"),
    ]),
    ("share", "Share and contribute", "Send your birds where they count", [
        ("iNaturalist in one tap", "Submit a recording as a sound observation, with location and date filled in.", "2-recording-v2", "Recording detail with share options"),
        ("eBird export", "Download your life list as a CSV that eBird imports.", "3-life-list-v2", "Life list ready for export"),
        ("BirdWeather", "Send your detections to BirdWeather's public map, or bring a BirdWeather station's sound into Chirp.", None, ""),
        ("BirdNET-Go", "Already running BirdNET-Go? Chirp brings in its clips, with spectrograms and playback, and changes nothing there.", None, ""),
        ("Bird Buddy and Haikubox", "Photos and sightings from a Bird Buddy feeder, and detections from a Haikubox, appear next to your own.", None, ""),
        ("Shared links", "Send anyone a link to a recording or your yard's birds, no account needed.", "7-my-notifications", "Sharing settings"),
    ]),
    ("apps", "Apps", "On every screen you own", [
        ("iPhone and iPad", "A native app with alerts, signed in to your own server or ourchirp.com.", "19-standard-birds", "Chirp on iPhone"),
        ("Apple Watch", "The latest bird on your wrist, with a tap to hear it.", "watch-heard", "Chirp on Apple Watch"),
        ("Apple TV", "Today's birds on the big screen, with photos and songs.", "tv-today", "Chirp on Apple TV"),
        ("Chirp Lite for the family", "A simpler app with big photos and the birds of the day, made for everyone in the house.", "lite-today", "Chirp Lite today view"),
        ("Web app on anything", "Works in any browser and installs as an app on Android, Windows, Mac and Linux.", "18-standard", "Chirp in a browser"),
        ("Bird names in 43 languages", "Choose a language for the whole site or just your device. 24 languages name nearly every species.", "feat-language", "Language settings"),
    ]),
    ("connect", "Integrations", "Plug it into everything", [
        ("Home Assistant and MQTT", "Each detection goes to your MQTT broker, and Home Assistant finds four sensors by itself: last bird, confidence, species today and detections today.", "feat-outputs", "MQTT and Home Assistant settings"),
        ("Grafana dashboard", "A ready-made Grafana dashboard with Prometheus built in: detections, species, top birds and stations.", "feat-grafana", "Grafana chart of top species"),
        ("OBS overlay and detection log", "Put the latest bird on a feeder livestream, or follow a plain-text log of every detection.", "feat-outputs", "Overlay and log settings"),
        ("Home cameras and network mics", "The Chirp camera bridge turns security cameras and network microphones into listening stations.", "15-devices", "Stations including cameras"),
    ]),
    ("run", "Run it your way", "Your server, your rules", [
        ("Your data stays under your control", "Run Chirp on your own server and nothing leaves it. Or use ourchirp.com and export or delete everything whenever you like.", None, ""),
        ("Self-host or hosted", "One Docker container on Unraid, a NAS or any Linux box, an all-in-one image, or a free site on ourchirp.com.", None, ""),
        ("Works anywhere in the world", "Pick your location once; species, time zone, °C/°F and km/miles follow.", "feat-location", "Location setup prompt"),
        ("Many sites, many people", "Run several yards on one server, invite family or a club, and choose who can change what.", None, ""),
        ("Stations away from home", "A cabin, a school or a friend's yard can send to your server over a private network.", None, ""),
        ("Backup, restore and export", "One-click backups and restore, plus CSV and audio downloads of your birds.", None, ""),
        ("Help when you need it", "Message the Chirp team from the app, attach a screenshot or log, and read the reply there.", "feat-support", "Help and Support"),
    ]),
]

# Comparison: Chirp first. Cells: (text, kind) kind in yes/no/part/num/text
Y, N, P = "yes", "no", "part"
CHIRP_COL = ' class="chirp"'
COMPARE_COLS = ["Chirp", "BirdNET-Pi", "BirdWeather PUC", "BirdNET-Go", "Haikubox"]
BEST_FOR = [
    "Everyone from tinkerers to birders who wants one private system for the yard, walks, cameras and many sites",
    "Tinkerers with a spare Raspberry Pi who want a free, open-source yard station",
    "A ready-made weatherproof station that feeds a public world map",
    "Technical users who want one fast program with deep home-automation hooks",
    "Plug-and-play backyard birding, with the cloud and a yearly plan for full features",
]
COMPARE = [
    ("Cost and control", [
        ("Base cost", [("$0 + a DIY station", "num"), ("$0 + a Pi", "text"), ("$399 · $499 with bats", "text"), ("$0 + hardware", "text"), ("$199–299 + $59/yr for full features", "text")]),
        ("Your data under your control", [("Self-host, or hosted with export anytime", Y), ("", Y), ("Cloud", N), ("", Y), ("Cloud", N)]),
        ("Self-hosted or managed for you", [("Both", "num"), ("Self-host", "text"), ("Managed", "text"), ("Self-host", "text"), ("Managed", "text")]),
        ("No subscription needed for full features", [("", Y), ("", Y), ("", Y), ("", Y), ("", N)]),
    ]),
    ("What it hears", [
        ("Species it can name, default model", [("9,500+", "num"), ("6,522", "text"), ("6,522", "text"), ("6,522", "text"), ("6,000+", "text")]),
        ("AI models for birds", [("BirdNET v3|BirdNET 2.4|Perch v2|Nighthawk", "list"), ("BirdNET 2.4", "text"), ("—", "text"), ("BirdNET 2.4|BirdNET v3|Perch v2", "list"), ("—", "text")]),
        ("Night flight call species", [("82", "num"), ("0", "text"), ("0", "text"), ("0", "text"), ("0", "text")]),
        ("Bats", [("", Y), ("", N), ("$499 Bat Edition", Y), ("", Y), ("Bird + bat model", Y)]),
        ("24/7 station listening", [("", Y), ("", Y), ("", Y), ("", Y), ("", Y)]),
        ("Identify birds with your phone", [("", Y), ("", N), ("", Y), ("", N), ("", N)]),
        ("Live listening through a remote station", [("", Y), ("", Y), ("", N), ("", Y), ("", N)]),
        ("Home cameras and network mics as stations", [("", Y), ("RTSP", Y), ("", N), ("RTSP", Y), ("", N)]),
        ("Weatherproof station", [("DIY build guide", Y), ("DIY", N), ("", Y), ("", N), ("Needs a covered outlet", P)]),
    ]),
    ("Apps", [
        ("Native apps", [("iPhone · iPad · Watch · TV", "num"), ("", N), ("iOS · Android", "text"), ("", N), ("iOS · Android", "text")]),
        ("Apple Watch app", [("", Y), ("", N), ("", N), ("", N), ("", N)]),
        ("Apple TV app", [("", Y), ("", N), ("", N), ("", N), ("", N)]),
        ("Web app", [("", Y), ("", Y), ("", Y), ("", Y), ("", Y)]),
        ("Bird-name languages", [("43", "num"), ("—", "text"), ("—", "text"), ("40+", "text"), ("10", "text")]),
        ("Easy guided setup", [("", Y), ("", N), ("", Y), ("Wizard", P), ("", Y)]),
    ]),
    ("Your birds", [
        ("Spectrograms", [("", Y), ("", Y), ("", Y), ("", Y), ("—", "text")]),
        ("Bird profiles: photos, songs, range maps, facts", [("", Y), ("", P), ("", Y), ("", P), ("", P)]),
        ("Life list with new-species alerts", [("", Y), ("", P), ("—", "text"), ("", Y), ("", Y)]),
        ("Field guide of expected birds by month", [("", Y), ("", N), ("", N), ("", N), ("", N)]),
        ("Daily journal and digest", [("", Y), ("Charts", P), ("", P), ("", N), ("Summaries", Y)]),
        ("Phone and email alerts", [("", Y), ("", Y), ("—", "text"), ("", Y), ("Paid plan", Y)]),
    ]),
    ("Share and connect", [
        ("iNaturalist submission", [("", Y), ("", N), ("", N), ("", N), ("", N)]),
        ("eBird export", [("", Y), ("", N), ("—", "text"), ("", N), ("", N)]),
        ("BirdWeather sharing", [("", Y), ("", Y), ("", Y), ("", Y), ("", N)]),
        ("Bird Buddy feeder", [("", Y), ("", N), ("", N), ("", N), ("", N)]),
        ("Haikubox import", [("", Y), ("", N), ("", N), ("", N), ("—", "text")]),
        ("Home Assistant (MQTT auto-discovery)", [("", Y), ("Add-on", P), ("", P), ("", Y), ("", N)]),
        ("Prometheus and Grafana", [("Dashboard included", Y), ("", N), ("", N), ("Prometheus", Y), ("", N)]),
        ("OBS stream overlay", [("", Y), ("", N), ("", N), ("", Y), ("", N)]),
        ("Data export: CSV and audio", [("", Y), ("", Y), ("API", Y), ("", Y), ("—", "text")]),
    ]),
    ("Scale", [
        ("Many stations in one view", [("", Y), ("", N), ("", Y), ("", P), ("—", "text")]),
        ("Many sites and people with roles", [("", Y), ("", N), ("", P), ("", N), ("Share link", P)]),
        ("Stations away from home", [("", Y), ("", N), ("Cellular", Y), ("", N), ("", N)]),
        ("Backup and restore", [("", Y), ("", P), ("Cloud", "text"), ("", Y), ("Cloud", "text")]),
    ]),
]

STYLE = """
  :root { color-scheme: dark; --bg: #0a160c; --panel: #13261a; --line: rgba(245,239,230,.1); --ink: #f5efe6; --ink2: #d8d1c5; --ink3: #9fb0a2;
          --amber: #fbbf24; --orange: #fb923c; --leaf: #4ade80; --red: #f87171; }
  html, body { margin: 0; background: var(--bg); color: var(--ink); font: 16px/1.6 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
  html { scroll-behavior: smooth; scroll-padding-top: 20px; }
  a { color: var(--orange); }
  .wrap { max-width: 1120px; margin: 0 auto; padding: 0 20px; }
  .top { display: flex; align-items: center; gap: 16px; flex-wrap: wrap; padding: 18px 0; font-size: 14px; }
  .top .brand { display: flex; align-items: center; gap: 10px; color: var(--ink); font-weight: 700; font-size: 18px; text-decoration: none; margin-right: auto; }
  .top .brand img { width: 30px; height: 30px; }
  .top a.on { color: var(--amber); }
  header { padding: 28px 0 8px; text-align: center; }
  h1 { font-size: clamp(32px, 6vw, 50px); line-height: 1.08; margin: 12px 0; letter-spacing: -.02em; }
  h1 em { font-style: normal; color: var(--amber); }
  .lede { max-width: 720px; margin: 0 auto; color: var(--ink2); font-size: 18px; }
  .cta { display: flex; gap: 12px; justify-content: center; flex-wrap: wrap; margin: 22px 0 6px; }
  .btn { display: inline-block; padding: 12px 22px; border-radius: 999px; font-weight: 600; text-decoration: none; font-size: 15px; }
  .btn-primary { background: var(--amber); color: #1a1405; }
  .btn-ghost { border: 1px solid var(--line); color: var(--ink); }
  .jump { display: flex; gap: 8px; flex-wrap: wrap; justify-content: center; margin: 18px 0 0; }
  .jump a { font-size: 14px; padding: 6px 12px; border-radius: 999px; border: 1px solid var(--line); color: var(--ink2); text-decoration: none; }
  section { padding: 40px 0 8px; }
  .eyebrow { color: var(--amber); font-size: 13px; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; }
  h2 { font-size: clamp(24px, 3.6vw, 32px); margin: 6px 0 14px; letter-spacing: -.01em; }
  p, li { color: var(--ink2); }
  .feats { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 16px; }
  .feat { background: var(--panel); border: 1px solid var(--line); border-radius: 18px; overflow: hidden; display: flex; flex-direction: column; }
  .feat .pic { height: 230px; overflow: hidden; background: #07110a; border-bottom: 1px solid var(--line); }
  .feat .pic img { display: block; width: 100%; height: 100%; object-fit: cover; object-position: top; }
  .feat .pic.wide img { object-fit: contain; object-position: center; }
  .feat .body { padding: 14px 16px 16px; }
  .feat h3 { margin: 0 0 4px; font-size: 17px; color: var(--ink); }
  .feat p { margin: 0; font-size: 14.5px; }
  .feat.text { justify-content: center; border-style: dashed; }
  .tablewrap { overflow-x: auto; border: 1px solid var(--line); border-radius: 18px; }
  table.cmp { width: 100%; border-collapse: separate; border-spacing: 0; font-size: 14.5px; min-width: 860px; }
  table.cmp th, table.cmp td { padding: 11px 12px; border-bottom: 1px solid var(--line); text-align: center; vertical-align: middle; }
  table.cmp th:first-child, table.cmp td:first-child { text-align: left; color: var(--ink); position: sticky; left: 0; background: var(--bg); z-index: 1; min-width: 190px; }
  table.cmp thead th { font-size: 15px; color: var(--ink); background: var(--bg); }
  table.cmp .chirp { background: rgba(251,191,36,.09); border-left: 2px solid var(--amber); border-right: 2px solid var(--amber); }
  table.cmp thead .chirp { color: var(--amber); font-size: 17px; border-top: 2px solid var(--amber); border-radius: 12px 12px 0 0; }
  table.cmp tbody tr:last-child .chirp { border-bottom: 2px solid var(--amber); }
  table.cmp tr.best td { font-size: 13.5px; color: var(--ink2); text-align: left; vertical-align: top; line-height: 1.45; }
  table.cmp tr.best td.chirp { color: var(--ink); }
  table.cmp tr.grp td { background: var(--panel); color: var(--amber); font-size: 12px; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; text-align: left; }
  table.cmp tr.grp td.chirp { background: rgba(251,191,36,.14); }
  .y, .n, .p { display: inline-flex; width: 22px; height: 22px; border-radius: 50%; align-items: center; justify-content: center; font-weight: 800; font-size: 13px; }
  .y { background: rgba(74,222,128,.18); color: var(--leaf); }
  .n { background: rgba(248,113,113,.14); color: var(--red); }
  .p { background: rgba(251,191,36,.16); color: var(--amber); }
  .num { font-weight: 800; color: var(--amber); font-size: 16px; }
  ul.models { display: inline-block; margin: 0; padding-left: 18px; text-align: left; line-height: 1.55; vertical-align: top; }
  ul.models li { color: inherit; }
  .sub { display: block; font-size: 12.5px; color: var(--ink3); margin-top: 2px; }
  .legend { font-size: 13px; color: var(--ink3); margin: 10px 2px 0; }
  footer { border-top: 1px solid var(--line); margin-top: 56px; padding: 22px 0 40px; font-size: 14px; color: var(--ink3); }
  footer .links { display: flex; gap: 16px; flex-wrap: wrap; margin-top: 8px; }
  /* Same heading typeface as the rest of the site (about.html --serif). */
  h1, h2, h3, .top .brand { font-family: ui-serif, "Iowan Old Style", "Palatino Linotype", Palatino, Georgia, serif; font-weight: 600; letter-spacing: -.01em; }
  .top .brand { font-size: 21px; }
"""


def head(title, desc, path, image):
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<link rel="icon" href="favicon.ico?v={V}" sizes="16x16 32x32 48x48">
<link rel="icon" href="favicon.svg?v={V}" type="image/svg+xml">
<link rel="apple-touch-icon" href="apple-touch-icon.png?v={V}">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<style>:where(img[width][height]){{height:auto}}</style>
<style>{STYLE}</style>
<script src="site.js?v={V}"></script>
</head>
<body>
<div class="wrap">
  <nav class="top">
    <a class="brand" href="about"><img width="100" height="100" src="logo.svg" alt="">Chirp</a>
    <a href="about">About</a><a href="features.html"{' class="on"' if path == 'features.html' else ''}>Features</a><a href="compare.html"{' class="on"' if path == 'compare.html' else ''}>Compare</a><a href="apps.html">Apps</a><a href="setup.html">Build a station</a><a href="/demo">Demo</a>
  </nav>
"""


FOOT = """
  <footer>
    <div>Chirp · bird and bat call detection that runs on your own hardware.</div>
    <div class="links"><a href="about">About</a><a href="features.html">Features</a><a href="compare.html">Compare</a><a href="apps.html">Apps</a><a href="setup.html">Setup guide</a><a href="guide.html">User guide</a><a href="support.html">Support</a><a href="privacy.html">Privacy</a></div>
  </footer>
</div>
</body>
</html>
"""


def img_tag(stem, alt):
    for ext in ("webp", "png", "jpg"):
        p = os.path.join(PUB, "about-img", f"{stem}.{ext}")
        if os.path.exists(p):
            w, h = Image.open(p).size
            return f'<img width="{w}" height="{h}" src="about-img/{stem}.{ext}?v={V}" alt="{html.escape(alt)}" loading="lazy" decoding="async">', w / h
    raise SystemExit(f"missing image {stem}")


def features_page():
    out = [head("Chirp features: everything it does, with screenshots",
                "Every Chirp feature with a screenshot: 24/7 stations, 9,500+ species, night flight calls, life list, bird profiles, iPhone, Watch and TV apps, Home Assistant, Grafana and more.",
                "features.html", "")]
    n = sum(len(g[3]) for g in FEATURES)
    out.append(f"""  <header>
    <div class="eyebrow">Features</div>
    <h1>Everything Chirp does, <em>in one place</em>.</h1>
    <p class="lede">{n} features, from a station in the yard to the app on your wrist. Built for everyone from tinkerers to birders, and your data stays under your control.</p>
    <div class="cta"><a class="btn btn-primary" href="/demo">Try the demo</a><a class="btn btn-ghost" href="compare.html">Compare with others</a></div>
    <div class="jump">{''.join(f'<a href="#{g[0]}">{html.escape(g[1])}</a>' for g in FEATURES)}</div>
  </header>
""")
    for gid, eyebrow, h2, items in FEATURES:
        out.append(f'  <section id="{gid}">\n    <div class="eyebrow">{html.escape(eyebrow)}</div>\n    <h2>{html.escape(h2)}</h2>\n    <div class="feats">\n')
        for title, text, stem, alt in items:
            if stem:
                tag, ratio = img_tag(stem, alt)
                wide = " wide" if ratio > 1.1 else ""
                out.append(f'      <div class="feat"><div class="pic{wide}">{tag}</div><div class="body"><h3>{html.escape(title)}</h3><p>{html.escape(text)}</p></div></div>\n')
            else:
                out.append(f'      <div class="feat text"><div class="body"><h3>{html.escape(title)}</h3><p>{html.escape(text)}</p></div></div>\n')
        out.append("    </div>\n  </section>\n")
    out.append("""  <section>
    <div class="cta"><a class="btn btn-primary" href="setup.html">Build a station</a><a class="btn btn-ghost" href="compare.html">See how Chirp compares</a></div>
  </section>
""")
    out.append(FOOT)
    return "".join(out)


def cell(text, kind, chirp):
    cls = ' class="chirp"' if chirp else ""
    t = html.escape(text)
    if kind == "yes":
        body = '<span class="y" aria-label="Yes">✓</span>'
    elif kind == "no":
        body = '<span class="n" aria-label="No">✕</span>'
    elif kind == "part":
        body = '<span class="p" aria-label="Partly">◐</span>'
    elif kind == "list":
        return f'<td{cls}><ul class="models">' + "".join(f"<li>{html.escape(x)}</li>" for x in text.split("|")) + "</ul></td>"
    elif kind == "num":
        return f'<td{cls}><span class="num">{t}</span></td>'
    else:
        return f"<td{cls}>{t}</td>"
    if t:
        body += f'<span class="sub">{t}</span>'
    return f"<td{cls}>{body}</td>"


def compare_page():
    out = [head("Chirp vs BirdNET-Pi, BirdWeather, BirdNET-Go and Haikubox",
                "Compare Chirp with BirdNET-Pi, BirdWeather PUC, BirdNET-Go and Haikubox: species, night flight calls, apps, Home Assistant, iNaturalist, eBird, cost and who owns your data.",
                "compare.html", "")]
    out.append("""  <header>
    <div class="eyebrow">Compare</div>
    <h1>How Chirp <em>compares</em>.</h1>
    <p class="lede">Chirp, BirdNET-Pi, BirdWeather, BirdNET-Go and Haikubox all name birds by sound. Here's what each one does, side by side.</p>
  </header>
  <section id="table">
    <div class="tablewrap">
    <table class="cmp">
      <thead><tr><th scope="col"></th>""")
    out.append("".join(f'<th scope="col"{CHIRP_COL if i == 0 else ""}>{html.escape(c)}</th>' for i, c in enumerate(COMPARE_COLS)))
    out.append("</tr></thead>\n      <tbody>\n")
    out.append('        <tr class="best"><td><b>Best for</b></td>' + "".join(
        f'<td{CHIRP_COL if i == 0 else ""}>{html.escape(b)}</td>' for i, b in enumerate(BEST_FOR)) + "</tr>\n")
    for grp, rows in COMPARE:
        out.append(f'        <tr class="grp"><td colspan="1">{html.escape(grp)}</td><td class="chirp"></td><td colspan="4"></td></tr>\n')
        for label, cells in rows:
            out.append(f"        <tr><td>{html.escape(label)}</td>" + "".join(cell(t, k, i == 0) for i, (t, k) in enumerate(cells)) + "</tr>\n")
    out.append("""      </tbody>
    </table>
    </div>
    <p class="legend"><span class="y">✓</span> yes &nbsp; <span class="p">◐</span> partly &nbsp; <span class="n">✕</span> no</p>
    <p class="legend">Other products' features as of December 2026, from their own websites and documentation. A dash means the maker doesn't say. AI models: the default is listed first; Chirp's Nighthawk is for night flight calls. Species counts are for the default model: what the app can name for Chirp, the published count for the others. Tell us if something has changed: <a href="support.html">support</a>.</p>
  </section>
  <section>
    <div class="cta"><a class="btn btn-primary" href="features.html">See every Chirp feature</a><a class="btn btn-ghost" href="/demo">Try the demo</a></div>
  </section>
""")
    out.append(FOOT)
    return "".join(out)


for name, fn in (("features.html", features_page), ("compare.html", compare_page)):
    with open(os.path.join(PUB, name), "w") as f:
        f.write(fn())
    print("wrote", name)
