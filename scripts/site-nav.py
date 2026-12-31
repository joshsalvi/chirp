#!/usr/bin/env python3
"""Puts the same menu on every public page (ourchirp.com only).

    python scripts/site-nav.py chirp-server-instances/frontend/public

Writes between the <!-- site-nav --> markers, right after <body>. Run it after
feature-pages.py and learn-pages.py, which rewrite their pages.
"""
import re
import sys
from pathlib import Path

LINKS = [("features.html", "Features"), ("compare.html", "Compare"), ("apps.html", "Apps"),
         ("setup.html", "Set up"), ("learn", "Learn"), ("support.html", "Help")]
# page -> the menu entry it belongs to
PAGES = {"about.html": None, "features.html": "features.html", "compare.html": "compare.html", "apps.html": "apps.html",
         "setup.html": "setup.html", "guide.html": "support.html", "learn.html": "learn", "support.html": "support.html",
         "troubleshooting.html": "support.html", "testflight.html": "support.html", "nest.html": None, "privacy.html": None}

CSS = """
  html { scroll-padding-top: 76px; }
  .sitenav { position: sticky; top: 0; z-index: 20; background: #0a160c; border-bottom: 1px solid rgba(245,239,230,.09);
             padding-top: env(safe-area-inset-top); font: 15px/1.2 -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Roboto, sans-serif; }
  .sitenav.still { position: static; }
  .sitenav .in { max-width: 1120px; margin: 0 auto; padding: 0 20px; height: 60px; display: flex; align-items: center; gap: 22px; }
  .sitenav a { color: #d8d1c5; text-decoration: none; white-space: nowrap; }
  .sitenav a:hover { color: #f5efe6; }
  .sitenav a.on { color: #fbbf24; }
  .sitenav a.home { display: flex; align-items: center; gap: 10px; margin-right: auto; color: #f5efe6;
                    font: 600 21px/1 ui-serif, "Iowan Old Style", "Palatino Linotype", Palatino, Georgia, serif; }
  .sitenav a.home img { width: 34px; height: 34px; margin: 0; }
  .sitenav a.in-btn { background: #fbbf24; color: #1a1405; font-weight: 600; border-radius: 999px; padding: 11px 18px; }
  .sitenav details { display: none; position: relative; border: 0; margin: 0; padding: 0; }
  .sitenav summary { list-style: none; cursor: pointer; color: #f5efe6; font-size: 15px; font-weight: 600; padding: 11px 16px; border: 1px solid rgba(245,239,230,.2); border-radius: 999px; }
  .sitenav summary::-webkit-details-marker { display: none; }
  .sitenav details summary::after { content: none !important; }
  .sitenav details[open] summary { background: rgba(245,239,230,.1); }
  .sitenav .drop { position: absolute; right: 0; top: calc(100% + 9px); width: 230px; padding: 8px; background: #13261a;
                   border: 1px solid rgba(245,239,230,.16); border-radius: 18px; box-shadow: 0 20px 50px rgba(0,0,0,.6); }
  .sitenav .drop a { display: block; padding: 13px 14px; font-size: 16.5px; border-radius: 12px; }
  .sitenav .drop a:hover { background: rgba(245,239,230,.06); }
  @media (max-width: 860px) { .sitenav .wide { display: none; } .sitenav details { display: block; } .sitenav .in { gap: 10px; } }
"""


def nav(page):
    here = PAGES.get(page, "learn")
    def link(href, text, extra=""):
        cls = " ".join(c for c in (extra, "on" if href == here else "") if c)
        return f'<a{" class=" + chr(34) + cls + chr(34) if cls else ""} href="/{href}">{text}</a>'
    wide = "\n    ".join(link(h, t, "wide") for h, t in LINKS)
    drop = "\n        ".join(link(h, t) for h, t in LINKS)
    still = " still" if page == "compare.html" else ""  # its product picker sticks to the top instead
    return f"""<!-- site-nav (scripts/site-nav.py) -->
<style>{CSS}</style>
<div class="sitenav{still}" role="navigation" aria-label="Chirp">
  <div class="in">
    <a class="home" href="{'#top' if page == 'about.html' else '/about'}"><img width="34" height="34" src="/logo.svg" alt="">Chirp</a>
    {wide}
    <details>
      <summary>Menu</summary>
      <div class="drop">
        {drop}
        <a href="/guide.html">User guide</a>
        <a href="/demo">Try the demo</a>
      </div>
    </details>
    <a class="in-btn" href="/login">Sign in</a>
  </div>
</div>
<!-- /site-nav -->
"""


def main(public):
    pages = list(PAGES) + [f"learn/{f.name}" for f in sorted((Path(public) / "learn").glob("*.html"))]
    for page in pages:
        p = Path(public) / page
        s = re.sub(r"<!-- site-nav \(.*?<!-- /site-nav -->\n", "", p.read_text(), flags=re.S)
        s, n = re.subn(r"<body>\n", lambda m: m.group(0) + nav(page), s, count=1)
        assert n == 1, page
        p.write_text(s)
    print("ok menu on", len(pages), "pages")


if __name__ == "__main__":
    main(sys.argv[1])
