#!/usr/bin/env python3
"""The comparison on Docker Hub, in the README and in Unraid Community Apps,
all from the table in scripts/feature-pages.py, so they always say what
ourchirp.com/compare.html says.

    python3 scripts/store-blurbs.py
"""
import ast
import re
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).parents[1]
src = (ROOT / "scripts" / "feature-pages.py").read_text()
ns = {"Y": "yes", "N": "no", "P": "part"}
for name in ("COMPARE_COLS", "COMPARE"):
    node = next(n for n in ast.parse(src).body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == name)
    exec(compile(ast.Module([node], []), "feature-pages.py", "exec"), ns)
ROWS = {label: cells for _, rows in ns["COMPARE"] for label, cells in rows}
PICK = ["Base cost", "No subscription needed for full features", "Your data under your control", "Species it can name, default model",
        "Night flight call species", "Bats", "Home cameras and network mics as stations", "Native apps",
        "Life list with new-species alerts", "Field guide of expected birds by month", "Home Assistant (MQTT auto-discovery)",
        "iNaturalist submission", "eBird export", "Many stations in one view", "Many sites and people with roles"]
MARK = {"yes": "✓", "no": "", "part": "partly"}


def cell(c):
    text, kind = c
    text = text.replace("|", ", ")
    if kind in MARK:
        return " ".join(x for x in (MARK[kind], f"({text})" if text and kind == "part" else text if kind == "yes" else "") if x)
    return text


TABLE = "\n".join(["| | " + " | ".join(ns["COMPARE_COLS"]) + " |", "|---|" + ":-:|" * len(ns["COMPARE_COLS"])]
                  + [f"| {label} | " + " | ".join(cell(c) for c in ROWS[label]) + " |" for label in PICK])

FREE = ("Everything is free for personal use: the server, the apps, and a hosted site on ourchirp.com if you'd rather not run a server. "
        "No subscription, no ads.")
COMPARE_MD = f"""## How it compares

{TABLE}

We make Chirp, so check our work: the [full comparison](https://ourchirp.com/compare.html) goes line by line, and there's a [tour of the features](https://ourchirp.com/features.html) with screenshots.

{FREE}"""

OVERVIEW = """Find out which birds live in your yard. Stations (a Raspberry Pi and a USB mic, or a camera you already own) listen day and night. This server names the birds with BirdNET, keeps the recordings and shows them in a web app and on your phone, watch and TV.

Everything is free: this server, the apps, and a hosted site on ourchirp.com if you'd rather not run one. No subscription, no ads.

How it compares: https://ourchirp.com/compare.html
• BirdNET-Pi runs everything on one Pi. Chirp puts many stations, cameras and people on one server, with iPhone, iPad, Watch and TV apps.
• BirdNET-Go is one fast program with great automation. Chirp adds night flight calls, a field guide, iNaturalist and eBird, and can bring in what BirdNET-Go hears.
• BirdWeather PUC is a ready-made box that costs $399 and keeps its data in the cloud. Chirp can import from it and share to its map.
• Haikubox costs $199-299 plus $59 a year for everything. With Chirp you pay for a Pi and a mic, and the recordings are yours.

What it does: https://ourchirp.com/features.html
• 9,500+ species with BirdNET v3, or choose Google Perch v2 or BirdNET 2.4
• 82 kinds of night flight call, owls, and bats with an ultrasonic mic (experimental)
• Recordings with spectrograms, a life list, bird profiles and range maps
• A field guide of who's around this month, statistics, and an optional daily journal
• Push and email alerts for new birds, or only the ones you're waiting for
• Sets up a new Raspberry Pi for you, and keeps your stations updated
• Home Assistant (MQTT discovery), Prometheus and Grafana, OBS overlay
• iNaturalist, eBird, BirdWeather, BirdNET-Go, Bird Buddy and Haikubox
• Bird names in 43 languages

Have a look first, no account needed: https://ourchirp.com/demo"""
EXTRA = {"chirp": "", "chirp-aio": "This version has the camera bridge built in, so outdoor cameras and network mics can be stations.\n\n",
         "chirp-aio-full": "This version has it all in one container: the camera bridge, Grafana with Prometheus, and Headscale with Caddy for stations away from home.\n\n"}
INTRO = {
 "chirp": """Find out which birds live in your yard. Stations listen day and night, this server names the birds with BirdNET and keeps the recordings, and you look at them in a browser or on your iPhone, iPad, Apple Watch or Apple TV.

- **Stations:** a Raspberry Pi and a USB microphone, or a camera you already own. The server sets up the Pi for you and keeps it updated.
- **Birds:** 9,500+ species with BirdNET v3. Google Perch v2 and BirdNET 2.4 are there if you want them, and so are night flight calls and bats.
- **What you get:** recordings with spectrograms, a life list, bird profiles, a field guide for your area, statistics and alerts.
- **Connects to:** Home Assistant, Prometheus and Grafana, OBS, iNaturalist, eBird, BirdWeather, BirdNET-Go, Bird Buddy and Haikubox.
- **AI writing, if you want it:** a daily journal and second opinions, with your own key or a local Ollama.
""",
}


def block(s, start, end, new):
    i = s.index(start); j = s.index(end, i)
    return s[:i] + new + s[j:]


for n in EXTRA:
    p = ROOT / "unraid" / "dockerhub" / f"{n}.md"
    s = p.read_text()
    start = "## How it compares" if "## How it compares" in s else "See every feature at"
    s = block(s, start, "## Quick start", COMPARE_MD + "\n\n")
    if n in INTRO:
        s = "# Chirp\n\n" + INTRO[n] + "\n" + s[s.index("## How it compares"):]
    p.write_text(s)
    p = ROOT / "unraid" / "templates" / f"{n}.xml"
    p.write_text(re.sub(r"<Overview>.*?</Overview>", lambda m: "<Overview>" + escape(EXTRA[n] + OVERVIEW) + "</Overview>", p.read_text(), flags=re.S))
r = ROOT / "README.md"
s = r.read_text()
if "## How it compares" in s:
    s = block(s, "## How it compares", "\n---", COMPARE_MD + "\n")
else:
    s = s.replace("\n---\n", f"\n---\n\n{COMPARE_MD}\n\n---\n", 1)
r.write_text(s)
print("ok store blurbs:", ", ".join(EXTRA), "README")
