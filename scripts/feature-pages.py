#!/usr/bin/env python3
"""Builds features.html and compare.html for ourchirp.com.

    python3 scripts/feature-pages.py chirp-server-instances/frontend/public

Edit FEATURES / COMPARE here, re-run, then run scripts/seo-pages.py so the
pages get their meta tags, structured data and sitemap entries.
"""
import html
import os
import re
import sys
from PIL import Image

PUB = sys.argv[1] if len(sys.argv) > 1 else "chirp-server-instances/frontend/public"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.join(ROOT, "scripts")
V = open(os.path.join(ROOT, "chirp-server-instances", "VERSION")).read().strip()

# (group id, eyebrow, heading, [(title, text, image stem or None, alt)])
# Third field: what stands beside the words.
#   shot:STEM        a large screenshot from about-img/ (the fourth field is its alt text)
#   icon:NAME        a line icon from scripts/feature-icons/ (Lucide)
#   logo:A,B|NAME    logos from scripts/logos/, or the icon NAME while a file is missing
# Keep screenshots to the few that say more than the words do.
FEATURES = [
    ("listen", "Listening", "What it can hear", [
        ("24/7 listening stations", "A Raspberry Pi with a microphone stays outside, listens all the time and sends each bird call to your Chirp server. You can add a Google Coral if you want it to work faster, but it doesn't need one.", "icon:radio", ""),
        ("9,500+ species, and a choice of AI models", "After the station names a bird, the server checks the recording again with BirdNET v3, using your location and the time of year. You can switch it to Google Perch v2 or BirdNET 2.4 if you want to compare them.", "shot:17-recording-top", "A recording with its detected birds"),
        ("Night flight calls", "A lot of birds migrate at night and call to each other as they fly over. If you turn on Nighthawk, Chirp picks out those calls and sorts them into 82 species or groups.", "icon:moon", ""),
        ("Owls and low calls", "Owl hoots are so low that they get squashed into the bottom of a normal spectrogram. The low-pitch view stretches that part out so you can see each hoot.", "icon:audio-lines", ""),
        ("Live Detect on your phone", "You can use your phone's microphone to identify whatever's singing near you, and it saves what it hears with the rest of your recordings.", "icon:mic", ""),
        ("Listen live through any station", "You can listen to your yard while you're somewhere else, and the names come up on the screen as the birds call.", "shot:20-live-station", "Listening through the ChirpPi station, which has just heard a Tufted Titmouse"),
        ("Chirp Live for walks", "This is a separate iPhone app that identifies birds on the phone, so it works without a signal, and it saves each walk so you can go back to it.", "icon:footprints", ""),
        ("Bats (experimental)", "With an ultrasonic microphone Chirp can record bats too. It'll suggest a species, but some of those are wrong, so treat it as a guess.", "icon:ear", ""),
    ]),
    ("birds", "Your birds", "Looking back at what it heard", [
        ("A dashboard for today", "This is the page I look at when I check in. It has the birds that have been by today and when it was busy, and there are three versions of it depending on how many charts you want to see.", "shot:18-standard", "Dashboard: 15 birds today, the latest an American Robin"),
        ("Recordings with spectrograms", "Every recording is saved with a spectrogram, and each bird is marked at the point where it sings, so you can drag to that part and listen.", "shot:21-recording-four", "A recording with four birds, each marked in its color on the spectrogram"),
        ("Recordings you can filter", "You can filter by bird, station, date or confidence. If I want to hear the Scarlet Tanagers from June, I can pick the bird and the dates.", "icon:filter", ""),
        ("Life list", "Every species heard in your yard goes on here, with how often it's been heard and the first and last dates. A life list was one of the reasons I built Chirp, along with wanting something that's nice to use and easy to share with family and other people who like birds.", "icon:list-checks", ""),
        ("Bird profiles", "Each bird has a page where you can learn about it, with photos, songs from Xeno-canto, some background from Wikipedia and range maps. It also shows how common the bird is in your area, from eBird.", "shot:23-barred-owl", "Barred Owl profile"),
        ("Field Guide for your area", "This uses eBird to show which birds you'd expect where you live each month, and marks the ones you've already heard.", "icon:book-open", ""),
        ("Statistics and diversity", "You can see which hours and months are busiest in your yard, and how the mix of species changes over the year.", "shot:22-stats-hours", "Recordings by month and by hour of day"),
        ("A daily journal", "AI writes a few sentences about each day in your yard, with the weather and any birds that stood out. You can turn it off.", "icon:newspaper", ""),
        ("Daily digest", "The digest covers yesterday's birds and how many times each one was heard, and it picks out the best recording.", "icon:bar-chart-3", ""),
        ("Alerts", "You can get a notification or an email when there's a new species, or only for particular birds you pick.", "icon:bell", ""),
    ]),
    ("share", "Share and contribute", "Sharing your birds", [
        ("iNaturalist in one tap", "You can send a recording in as a sound observation with the place and date already filled in, and people there will help check the ID.", "logo:inaturalist|leaf", ""),
        ("eBird export", "Your life list downloads as a CSV that you can import into eBird. Look it over first and take out anything you haven't listened to.", "logo:ebird|download", ""),
        ("BirdWeather", "Chirp can put your detections on BirdWeather's public map, and if you have a BirdWeather station it can bring that station's recordings in as well.", "logo:birdweather|map-pinned", ""),
        ("BirdNET-Go", "If you're already running BirdNET-Go you can keep it. Chirp reads its clips and doesn't change anything there.", "logo:birdnetgo|audio-waveform", ""),
        ("Bird Buddy and Haikubox", "We have both of these at home, and their birds show up in Chirp next to the ones our stations hear. Bird Buddy sends its photos too.", "logo:birdbuddy,haikubox|camera", ""),
        ("Shared links", "You can send someone a link to a recording or to your yard's birds, and they don't need an account to open it.", "icon:link", ""),
    ]),
    ("apps", "Apps", "Where you can use it", [
        ("iPhone and iPad", "The app does what the website does and adds alerts. It works with ourchirp.com or with a server you run.", "shot:19-standard-birds", "Chirp on iPhone"),
        ("Apple Watch", "You can see the latest bird on your watch and tap to hear it.", "shot:watch-heard", "Chirp on Apple Watch"),
        ("Apple TV", "It shows today's birds on the TV with their photos, and plays the recordings.", "shot:tv-today", "Chirp on Apple TV"),
        ("Chirp Lite", "This is a friendly, pared-down view of Chirp. It's mostly big photos that you tap to hear, without the charts and settings.", "shot:lite-today", "Chirp Lite today view"),
        ("In a browser", "Chirp works in any browser, and you can install it like an app on a computer or an Android phone.", "icon:globe", ""),
        ("Bird names in 43 languages", "You can choose a language for the whole site or just for your device. Of the 43, 24 have a name for nearly every species.", "icon:languages", ""),
    ]),
    ("connect", "Integrations", "For the tinkerers", [
        ("Home Assistant and MQTT", "Each detection goes to your MQTT broker, and Home Assistant picks up four sensors without any setup (last bird, confidence, species today and detections today).", "logo:homeassistant,mqtt|server", ""),
        ("Grafana dashboard", "There's a Grafana dashboard ready to go with Prometheus built in, if you'd like to see your detections and stations that way.", "logo:grafana,prometheus|bar-chart-3", ""),
        ("OBS overlay and detection log", "If you stream your feeder, you can put the latest bird on the video. There's also a plain-text log of every detection.", "logo:obsstudio|cctv", ""),
        ("Home cameras and network mics", "If you have a security camera with a microphone, the Chirp camera bridge can turn it into a station. Network microphones work too.", "icon:cctv", ""),
    ]),
    ("run", "Running it", "Setup and hosting", [
        ("Your recordings", "If you run Chirp at home, your recordings stay there unless you share them. If I host it for you, you can export or delete everything whenever you like.", "icon:shield-check", ""),
        ("Docker or a hosted site", "The server is one Docker container that runs on Unraid, a NAS or most Linux computers. If you'd rather not run one, I can host a site for you on ourchirp.com, and that's free too.", "logo:docker,unraid|server", ""),
        ("Sets up your Raspberry Pi", "If your Pi is already on the network, you pick it from a list and Chirp installs itself. For a new one, it makes two files that you copy to the memory card. If a station loses its Wi-Fi later, you can fix that over Bluetooth.", "icon:wrench", ""),
        ("Stations that stay up to date", "You can update a station from its page, or have it update itself in the early afternoon when the birds are quiet. If the new version doesn't start, it goes back to the old one.", "icon:refresh-cw", ""),
        ("Anywhere in the world", "Once you set your location, Chirp uses the right species list and time zone for it, along with miles or kilometers and Fahrenheit or Celsius.", "icon:earth", ""),
        ("More than one site", "One server can run several yards. You can invite people to each one and choose who's allowed to change things.", "icon:users", ""),
        ("Stations away from home", "A station somewhere else, like a friend's yard, can send its recordings to your server over a private network.", "icon:tent-tree", ""),
        ("Backup, restore and export", "You can back up and restore from Settings, and download your bird list as a CSV or any recording as audio.", "icon:archive-restore", ""),
        ("Asking for help", "You can write to me from inside the app and attach a screenshot. My reply shows up there too.", "icon:message-circle", ""),
    ]),
]

# Comparison: Chirp first. Cells: (text, kind) kind in yes/no/part/num/text
Y, N, P = "yes", "no", "part"
CHIRP_COL = ' class="chirp"'
COMPARE_COLS = ["Chirp", "BirdNET-Pi", "BirdWeather PUC", "BirdNET-Go", "Haikubox"]
BEST_FOR = [
    "People who want one system for the yard, walks and home cameras that the rest of the family can use too",
    "Tinkerers with a spare Raspberry Pi who want a free, open-source yard station",
    "A ready-made weatherproof station that feeds a public world map",
    "People who like small tools and want one fast program with a lot of home automation",
    "A ready-made box that you plug in, with a yearly plan for the full features",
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
  .shots { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 440px), 1fr)); gap: 20px; margin: 6px 0 30px; }
  .shotcard { display: grid; grid-template-columns: 1fr minmax(0, 210px); gap: 22px; background: var(--panel); border: 1px solid var(--line); border-radius: 22px; padding: 26px 26px 0; overflow: hidden; }
  .shotcard .body { padding-bottom: 26px; align-self: center; }
  .shotcard h3 { margin: 0 0 8px; font-size: 21px; line-height: 1.25; color: var(--ink); }
  .shotcard p { margin: 0; font-size: 15.5px; }
  .shotcard .pic { max-height: 330px; align-self: end; overflow: hidden; border: 5px solid #050b06; border-bottom: 0; border-radius: 28px 28px 0 0; outline: 1px solid rgba(245,239,230,.16); background: #07110a; }
  .shotcard .pic img { display: block; width: 100%; height: auto; }
  .shotcard.watch .pic, .shotcard.wide .pic { max-height: none; align-self: center; margin-bottom: 26px; border-bottom: 5px solid #050b06; }
  .shotcard.watch .pic { border-radius: 34px; }
  .shotcard.wide .pic { border-radius: 12px; }
  .shotcard.wide { grid-template-columns: 1fr minmax(0, 260px); }
  .feats { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 300px), 1fr)); gap: 26px 32px; }
  .feat { display: flex; gap: 14px; align-items: flex-start; }
  .feat h3 { margin: 0 0 3px; font-size: 17px; color: var(--ink); }
  .feat p { margin: 0; font-size: 15px; }
  .mark { flex: none; display: flex; align-items: center; justify-content: center; gap: 8px; width: 42px; height: 42px; border-radius: 12px; background: rgba(251,191,36,.1); color: var(--amber); }
  .mark svg { width: 21px; height: 21px; }
  .mark.logo { background: rgba(245,239,230,.08); color: var(--ink); width: auto; min-width: 42px; box-sizing: border-box; padding: 0 9px; }
  .mark.logo svg { width: 24px; height: 24px; fill: currentColor; }
  @media (max-width: 520px) {
    .shotcard, .shotcard.wide { grid-template-columns: 1fr; padding: 22px 22px 0; gap: 0; }
    .shotcard .body { padding-bottom: 18px; }
    .shotcard .pic { max-height: 300px; width: min(100%, 250px); box-sizing: border-box; justify-self: center; }
    .shotcard.watch .pic { width: 170px; margin-bottom: 22px; }
    .shotcard.wide .pic { width: 100%; margin-bottom: 22px; }
  }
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
  .vs-in { position: absolute; opacity: 0; pointer-events: none; }
  .vs-pick { display: none; }
  /* Phones: Chirp against one product at a time (radio buttons, no script).
     Each row's label sits above its two answers. */
  @media (max-width: 760px) {
    .tablewrap { position: relative; overflow: visible; }
    .vs-pick { --bar: 58px; display: flex; gap: 4px; position: sticky; top: 0; z-index: 3; box-sizing: border-box; height: calc(var(--bar) + env(safe-area-inset-top));
               padding: calc(8px + env(safe-area-inset-top)) 8px 6px; background: var(--bg); border-radius: 18px 18px 0 0; }
    .vs-pick label { flex: 1 1 auto; display: flex; align-items: center; justify-content: center; min-height: 44px; padding: 0 4px; border: 1px solid var(--line);
                     border-radius: 12px; font-size: 13.5px; color: var(--ink2); white-space: nowrap; cursor: pointer; }
    #vs1:checked ~ .vs-pick label[for=vs1], #vs2:checked ~ .vs-pick label[for=vs2],
    #vs3:checked ~ .vs-pick label[for=vs3], #vs4:checked ~ .vs-pick label[for=vs4] { background: var(--ink); border-color: var(--ink); color: #0a160c; font-weight: 700; }
    #vs1:focus-visible ~ .vs-pick label[for=vs1], #vs2:focus-visible ~ .vs-pick label[for=vs2],
    #vs3:focus-visible ~ .vs-pick label[for=vs3], #vs4:focus-visible ~ .vs-pick label[for=vs4] { outline: 2px solid var(--amber); outline-offset: 2px; }
    table.cmp { display: block; min-width: 0; font-size: 15px; }
    table.cmp tbody { display: block; }
    table.cmp thead { display: block; position: sticky; top: calc(58px + env(safe-area-inset-top)); z-index: 2; background: var(--bg); }
    table.cmp tr { display: grid; grid-template-columns: 1fr 1fr; border-bottom: 1px solid var(--line); }
    table.cmp tbody tr:last-child { border-bottom: 0; }
    table.cmp th, table.cmp td { display: none; border-bottom: 0; padding: 6px 12px 12px; }
    table.cmp thead th { padding: 8px 12px; }
    table.cmp thead th:first-child { display: none; }
    table.cmp tbody td:first-child { display: block; grid-column: 1 / -1; position: static; min-width: 0; padding: 12px 14px 6px; text-align: center; font-size: 14px; color: var(--ink3); }
    table.cmp th.chirp, table.cmp td.chirp,
    #vs1:checked ~ table.cmp tr > :nth-child(3), #vs2:checked ~ table.cmp tr > :nth-child(4),
    #vs3:checked ~ table.cmp tr > :nth-child(5), #vs4:checked ~ table.cmp tr > :nth-child(6) { display: block; }
    table.cmp .chirp, table.cmp thead .chirp, table.cmp tbody tr:last-child .chirp { border: 0; border-radius: 0; background: none; }
    table.cmp thead .chirp { font-size: 16px; }
    table.cmp tr.best td { font-size: 14px; }
    table.cmp tr.grp { display: block; background: var(--panel); }
    table.cmp tr.grp td:first-child { padding: 10px 14px; color: var(--amber); font-size: 12px; text-align: left; }
    #vs1:checked ~ table.cmp tr.grp td:not(:first-child), #vs2:checked ~ table.cmp tr.grp td:not(:first-child),
    #vs3:checked ~ table.cmp tr.grp td:not(:first-child), #vs4:checked ~ table.cmp tr.grp td:not(:first-child) { display: none; }
  }
  @media (max-width: 370px) { .vs-pick { gap: 3px; padding-left: 5px; padding-right: 5px; } .vs-pick label { padding: 0 1px; font-size: 12px; } }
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


def svg(folder, name):
    path = os.path.join(HERE, folder, f"{name}.svg")
    return open(path).read().strip() if os.path.exists(path) else None


def mark(visual):
    """The icon or logos beside a feature. A logo file that isn't there yet falls back to its icon."""
    kind, _, spec = visual.partition(":")
    names, _, fallback = spec.partition("|")
    if kind == "logo":
        logos = [x for x in (svg("logos", n) for n in names.split(",")) if x]
        if logos:
            return '<div class="mark logo" aria-hidden="true">' + "".join(re.sub(r"<title>.*?</title>", "", x) for x in logos) + "</div>"
        names = fallback
    icon = svg("feature-icons", names)
    if not icon:
        raise SystemExit(f"missing icon {names}")
    return f'<div class="mark" aria-hidden="true">{icon}</div>'


def features_page():
    out = [head("Chirp features: listening, recordings, apps and integrations",
                "Everything Chirp does: 24/7 stations, 9,500+ species, night flight calls, life list, bird profiles, iPhone, Watch and TV apps, Home Assistant, Grafana and more.",
                "features.html", "")]
    n = sum(len(g[3]) for g in FEATURES)
    out.append(f"""  <header>
    <div class="eyebrow">Features</div>
    <h1>Chirp <em>features</em></h1>
    <p class="lede">This started as a way to listen to our yard and it's grown a lot since then, so there are {n} things on this page. You won't need most of them to get started.</p>
    <div class="cta"><a class="btn btn-primary" href="/demo">Try the demo</a><a class="btn btn-ghost" href="compare.html">Compare with others</a></div>
    <div class="jump">{''.join(f'<a href="#{g[0]}">{html.escape(g[1])}</a>' for g in FEATURES)}</div>
  </header>
""")
    for gid, eyebrow, h2, items in FEATURES:
        out.append(f'  <section id="{gid}">\n    <div class="eyebrow">{html.escape(eyebrow)}</div>\n    <h2>{html.escape(h2)}</h2>\n')
        shots = [i for i in items if i[2].startswith("shot:")]
        rest = [i for i in items if not i[2].startswith("shot:")]
        if shots:
            out.append('    <div class="shots">\n')
            for title, text, visual, alt in shots:
                tag, ratio = img_tag(visual[5:], alt)
                shape = "wide" if ratio > 1.1 else "watch" if ratio > .7 else "tall"
                out.append(f'      <div class="shotcard {shape}"><div class="body"><h3>{html.escape(title)}</h3><p>{html.escape(text)}</p></div><div class="pic">{tag}</div></div>\n')
            out.append("    </div>\n")
        out.append('    <div class="feats">\n')
        for title, text, visual, _ in rest:
            out.append(f'      <div class="feat">{mark(visual)}<div><h3>{html.escape(title)}</h3><p>{html.escape(text)}</p></div></div>\n')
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
    <h1>How Chirp <em>compares</em></h1>
    <p class="lede">These five all identify birds by sound, and they're all good at it. I make Chirp, so I'm not neutral, but I've tried to be fair and I'd rather you got the one that suits you. We still have a Haikubox at home ourselves.</p>
  </header>
  <section id="table">
    <div class="tablewrap">
""")
    others = list(enumerate(COMPARE_COLS))[1:]
    out.append("".join(f'    <input class="vs-in" type="radio" name="vs" id="vs{i}" aria-label="Compare Chirp with {html.escape(c)}"{" checked" if i == 1 else ""}>\n'
                       for i, c in others))
    out.append('    <div class="vs-pick">' + "".join(
        f'<label for="vs{i}">{html.escape(c.replace("BirdWeather ", ""))}</label>' for i, c in others) + "</div>\n")
    out.append("""    <table class="cmp">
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
    <p class="legend">Other products' features as of December 2026, from their own websites and documentation. A dash means the maker doesn't say. AI models: the default is listed first; Chirp's Nighthawk is for night flight calls. Species counts are for the default model: what the app can name for Chirp, the published count for the others. If something has changed, please let me know through <a href="support.html">support</a>.</p>
  </section>
  <section>
    <div class="cta"><a class="btn btn-primary" href="features.html">See every Chirp feature</a><a class="btn btn-ghost" href="/demo">Try the demo</a></div>
  </section>
""")
    out.append(FOOT)
    page = "".join(out)
    # Phones lay the table out as a grid, which hides its structure from some
    # screen readers unless the roles are spelled out.
    for tag, role in (("table", "table"), ("thead", "rowgroup"), ("tbody", "rowgroup"), ("tr", "row"),
                      ("th", "columnheader"), ("td", "cell")):
        page = re.sub(rf"<{tag}(?=[ >])", f'<{tag} role="{role}"', page)
    return page


for name, fn in (("features.html", features_page), ("compare.html", compare_page)):
    with open(os.path.join(PUB, name), "w") as f:
        f.write(fn())
    print("wrote", name)
