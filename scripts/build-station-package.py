#!/usr/bin/env python3
"""Packs chirp-device/ into the file servers hand to stations.

    python scripts/build-station-package.py

Writes app/firmware/chirp-device-VERSION.tar.gz and index.json in both
servers. Same input, same bytes. Keeps the last KEEP versions, so a station
can be rolled back. config.yaml (someone's own settings) never goes in.
"""
import gzip
import hashlib
import io
import json
import re
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEV = ROOT / "chirp-device"
KEEP = 4
sys.path.insert(0, str(DEV))
from chirp_guard import MANAGED  # noqa: E402


def files():
    for name in MANAGED:
        p = DEV / name
        found = [p] if p.is_file() else sorted(p.rglob("*")) if p.is_dir() else []
        for f in found:
            if f.is_file() and "__pycache__" not in f.parts and f.suffix != ".pyc" and f.name != ".DS_Store":
                yield f


def build() -> bytes:
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.PAX_FORMAT) as t:
        for f in files():
            data = f.read_bytes()
            i = tarfile.TarInfo(f.relative_to(DEV).as_posix())
            i.size, i.mode, i.mtime = len(data), 0o755 if f.suffix == ".sh" else 0o644, 0
            t.addfile(i, io.BytesIO(data))
    out = io.BytesIO()
    with gzip.GzipFile(fileobj=out, mode="wb", mtime=0, filename="") as g:
        g.write(raw.getvalue())
    return out.getvalue()


def notes(version):
    text = (ROOT / "CHANGELOG.md").read_text()
    m = re.search(rf"^## {re.escape(version)} \(chirp-device\) — (\S+) — [A-Z]+ — (.+?)\n(.*?)(?=^## )", text, re.M | re.S)
    if not m:
        return {}
    return {"date": m.group(1), "title": m.group(2).strip(), "notes": re.findall(r"^- (.+)$", m.group(3), re.M)}


def number(version):
    return [int(x) for x in version.split(".")]


def main():
    version = (DEV / "VERSION").read_text().strip()
    data = build()
    for server in ("chirp-server", "chirp-server-instances"):
        folder = ROOT / server / "app" / "firmware"
        folder.mkdir(exist_ok=True)
        idx = folder / "index.json"
        have = {e["version"]: e for e in json.loads(idx.read_text())} if idx.exists() else {}
        name = f"chirp-device-{version}.tar.gz"
        (folder / name).write_bytes(data)
        have[version] = {"version": version, "file": name, "sha256": hashlib.sha256(data).hexdigest(), "size": len(data), **notes(version)}
        keep = sorted(have, key=number, reverse=True)[:KEEP]
        for p in folder.glob("*.tar.gz"):
            if p.name not in {have[v]["file"] for v in keep}:
                p.unlink()
        idx.write_text(json.dumps([have[v] for v in keep], indent=1, ensure_ascii=False) + "\n")
    print(f"ok station package {version}, {len(data) // 1024} kB")


if __name__ == "__main__":
    main()
