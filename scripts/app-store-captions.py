#!/usr/bin/env python3
"""App Store screenshots with a plain line above each: iPhone 6.9-inch
(1320 x 2868) and iPad 13-inch (2064 x 2752).

    python3 scripts/app-store-captions.py <plain screenshots> <out dir>

Plain screenshots come from monitor/chirp-ss-7.sh (name.png and ipad-name.png).
Needs Playwright and Chrome, and the headline font next to where you run it:
    npm i @fontsource/lora@5.1.0
"""
import base64
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

SHOTS = [   # file name, line, plain screenshot
    ("1-today.png", "Who came by today?", "standard"),
    ("2-recording.png", "Listen to any of them.", "woodpecker"),
    ("3-owl.png", "It listens at night, too.", "owl"),
    ("4-bird.png", "Get to know the regulars.", "bluebird"),
    ("5-life-list.png", "Your list fills in by itself.", "life-list"),
    ("6-field-guide.png", "See who else is around this month.", "field-guide"),
    ("7-statistics.png", "See when your yard is busiest.", "statistics"),
]


def b64(p):
    return base64.b64encode(Path(p).read_bytes()).decode()


def html(font, img, line, w, h, size, top, width):
    return f"""<!doctype html><meta charset="utf-8"><style>
@font-face{{font-family:L;src:url(data:font/woff2;base64,{font}) format('woff2')}}
*{{margin:0;box-sizing:border-box}} body{{width:{w}px;height:{h}px;overflow:hidden;background:#16281b;color:#f5efe6;font-family:L,Georgia,serif}}
h1{{font-weight:600;font-size:{size}px;line-height:1.12;letter-spacing:-1px;padding:{int(top*.3)}px {int((w-width)/2)}px 0;height:{top}px;display:flex;align-items:center;text-wrap:balance}}
img{{display:block;width:{width}px;margin:0 auto;border-radius:{int(w*.055)}px;box-shadow:0 0 0 {int(w*.008)}px #070d08}}
</style><h1>{line}</h1><img src="data:image/png;base64,{img}">"""


def main(src, out):
    src, out = Path(src), Path(out)
    font = b64("node_modules/@fontsource/lora/files/lora-latin-600-normal.woff2")
    with sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception:
            b = p.chromium.launch(channel="chrome")
        for pre, folder, w, h, size, top, width in (("", out, 1320, 2868, 112, 520, 1130), ("ipad-", out / "ipad", 2064, 2752, 106, 420, 1780)):
            folder.mkdir(parents=True, exist_ok=True)
            page = b.new_page(viewport={"width": w, "height": h})
            for name, line, shot in SHOTS:
                page.set_content(html(font, b64(src / f"{pre}{shot}.png"), line, w, h, size, top, width))
                page.evaluate("document.fonts.ready")
                page.screenshot(path=str(folder / name))
        b.close()
    print("ok", len(SHOTS) * 2, "screenshots")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
