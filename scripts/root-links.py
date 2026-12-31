#!/usr/bin/env python3
"""Makes every link, picture and script on the public pages start with "/", so
a page works at any address it's opened at (/about, /about/, //about).

    python3 scripts/root-links.py chirp-server-instances/frontend/public

Run it last, after the other page scripts. Safe to run again.
"""
import re
import sys
from pathlib import Path

# href/src/poster values that aren't already "/…", "#…", "?…" or "scheme:".
ATTR = re.compile(r'(\s(?:href|src|poster|action)=")(?!/|#|\?|[a-zA-Z][a-zA-Z0-9+.-]*:|")(?:\./)?([^"]+")')
SRCSET = re.compile(r'(\s(?:srcset|imagesrcset)=")([^"]+)(")')


def root_links(html: str) -> str:
    html = ATTR.sub(r"\1/\2", html)
    return SRCSET.sub(lambda m: m[1] + ", ".join(
        p if re.match(r"/|[a-z]+:", p) else "/" + p for p in re.split(r",\s*", m[2].strip())) + m[3], html)


if __name__ == "__main__":
    public, n = Path(sys.argv[1]), 0
    for f in [*public.glob("*.html"), *public.glob("learn/*.html")]:
        s = f.read_text(encoding="utf-8")
        t = root_links(s)
        if t != s:
            f.write_text(t, encoding="utf-8"); n += 1
    print("ok root links:", n, "pages changed")
