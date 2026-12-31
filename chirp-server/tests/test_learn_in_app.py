"""The Learn page inside the app: text, pictures and links (scripts/learn-pages.py)."""
import json
import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "frontend" / "src"
GUIDES = json.loads((SRC / "lib" / "learnGuides.json").read_text())


def test_pictures_and_links_are_there():
    slugs = {g["slug"] for g in GUIDES}
    assert len(slugs) == len(GUIDES) >= 6
    for g in GUIDES:
        for name in re.findall(r'data-pic="([^"]+)"', g["body"]):
            assert (SRC / "assets" / "learn" / f"{name}.webp").exists(), name
        assert "src=" not in g["body"]
        for href in re.findall(r'href="([^"]+)"', g["body"]):
            assert href.startswith(("https://", "#")) or re.match(r"/learn/([\w-]+)", href).group(1) in slugs, href


def test_wide_tables_name_their_columns():
    """Without the names, a phone shows rows of bare values."""
    for g in GUIDES:
        for t in re.findall(r"<table.*?</table>", g["body"], re.S):
            if t.count("<th>") >= 3:
                assert not re.search(r"</td><td>", t), g["slug"]
