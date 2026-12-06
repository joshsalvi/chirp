#!/usr/bin/env python3
"""
Point this station at a Chirp server: sets upload and server_sync in
config.yaml (enabled, server_url, api_key, device_name) and keeps every
comment and other setting as it was.

    python tools/set_server.py config.yaml --server https://ourchirp.com --key chirp-… --name "Garden Pi"

Used by the one-line setup (curl …/install/CODE | bash); fine to run by
hand too.
"""
import argparse
import json
import re
import sys

KEY_LINE = re.compile(r"^(  )([A-Za-z_]+):(.*)$")


def set_values(text: str, section: str, values: dict) -> str:
    """Replaces `  key: …` lines directly under a top-level `section:`; adds
    any key the section doesn't have; adds the section if it's missing."""
    lines = text.splitlines()
    out, inside, seen, start = [], False, set(), None
    for line in lines:
        top = re.match(r"^([A-Za-z_]+):\s*(#.*)?$", line)
        if top:
            if inside:
                out[start + 1:start + 1] = [f"  {k}: {json.dumps(v)}" for k, v in values.items() if k not in seen]
            inside = top.group(1) == section
            if inside:
                start = len(out)
            out.append(line)
            continue
        m = KEY_LINE.match(line) if inside else None
        if m and m.group(2) in values and m.group(2) not in seen:
            seen.add(m.group(2))
            out.append(f"  {m.group(2)}: {json.dumps(values[m.group(2)])}")
            continue
        out.append(line)
    if inside:
        out[start + 1:start + 1] = [f"  {k}: {json.dumps(v)}" for k, v in values.items() if k not in seen]
    elif start is None:
        out += ["", f"{section}:"] + [f"  {k}: {json.dumps(v)}" for k, v in values.items()]
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    ap.add_argument("config")
    ap.add_argument("--server", required=True, help="e.g. https://ourchirp.com or http://192.168.1.50:8768")
    ap.add_argument("--key", required=True, help="device key from the server")
    ap.add_argument("--name", default="", help="station name shown in Devices")
    a = ap.parse_args(argv)
    server = a.server.rstrip("/")
    if not server.startswith(("http://", "https://")):
        print("--server must start with http:// or https://", file=sys.stderr)
        return 2
    with open(a.config) as f:
        text = f.read()
    text = set_values(text, "upload", {"enabled": True, "server_url": server + "/api/v1/recordings/upload",
                                       "api_key": a.key})
    sync = {"enabled": True, "server_url": server, "api_key": a.key}
    if a.name:
        sync["device_name"] = a.name
    text = set_values(text, "server_sync", sync)
    try:
        import yaml
        cfg = yaml.safe_load(text)
        assert cfg["server_sync"]["api_key"] == a.key and cfg["upload"]["server_url"].startswith(server)
    except ImportError:
        pass
    except Exception as e:
        print(f"config.yaml didn't read back correctly ({e}); left unchanged.", file=sys.stderr)
        return 1
    with open(a.config, "w") as f:
        f.write(text)
    print(f"Connected config.yaml to {server}" + (f" as {a.name}" if a.name else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
