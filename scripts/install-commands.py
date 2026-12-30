#!/usr/bin/env python3
"""Docker commands for each Chirp image on Linux, macOS, Windows, Unraid and Home Assistant.

    python3 scripts/install-commands.py

One list (IMAGES) fills every place that shows them:
- setup.html in both forks, between <!-- install:NAME --> and <!-- /install:NAME -->
- unraid/dockerhub/*.md and the bridge and Grafana READMEs, between the same markers
- frontend/src/lib/installCommands.json, which the app's Add a station reads

Linux gets host networking, so the bridge can search the network and stations
can find the server. Docker Desktop (macOS, Windows) runs containers in a
virtual machine, so there it's published ports and a named volume.
"""
import html
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEY = {"sh": '"$(openssl rand -hex 32)"', "ps": "\"$((New-Guid).ToString('N'))$((New-Guid).ToString('N'))\""}
SERVER = [("CHIRP_SECRET_KEY", KEY), ("CHIRP_GLOBAL_ADMIN_USERNAME", "yourname"), ("CHIRP_AUTH_ENABLED", "true"), ("TZ", "America/New_York")]
HA_REPO = "https://github.com/joshsalvi/chirp"
HA_ADD = "https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fjoshsalvi%2Fchirp"

# host: use the host's network on Linux. ports: (computer, container) elsewhere.
# amd64: the image is for Intel and AMD processors only.
IMAGES = {
    "chirp": dict(image="chirp", unraid="Chirp", host=True, ports=[(8768, 8765)], port_env=True, env=SERVER, data="/app/data", amd64=True,
                  after="Open {url8768}."),
    "chirp-aio": dict(image="chirp-aio", unraid="Chirp-AIO", host=True, ports=[(8768, 8765), (8095, 8095)], port_env=True, env=SERVER,
                      data="/app/data", amd64=True, after="Chirp is at {url8768} and the camera bridge at {url8095}."),
    "chirp-aio-full": dict(image="chirp-aio-full", unraid="Chirp-AIO-Full", host=True, ports=[(8768, 8765), (8095, 8095), (3000, 3000)],
                           port_env=True, env=SERVER, data="/app/data", amd64=True, linux_extra=["--cap-add NET_ADMIN --device /dev/net/tun"],
                           after="Chirp is at {url8768}, the camera bridge at {url8095} and Grafana at {url3000}.",
                           end="For the dashboard, choose <b>Make link</b> in Chirp under <b>Settings → MQTT, Home Assistant, OBS and Prometheus</b>, "
                               "add it to the command as <code>-e CHIRP_METRICS_URL=\"the link\"</code>, and run <code>docker rm -f chirp</code> and the command again.",
                           desktop_note="Stations away from home (Headscale and Caddy) need Linux or Unraid."),
    "chirp-bridge": dict(image="chirp-bridge", unraid="Chirp-Bridge", host=True, ports=[(8095, 8095)], env=[], data="/data", ha=True,
                         after="Open {url8095}.",
                         desktop_note="<b>Search this network</b> can't see past Docker Desktop, so type the camera's address; "
                                      "<b>Try the usual stream addresses</b> still works."),
    "chirp-grafana": dict(image="chirp-grafana", unraid="Chirp-Grafana", host=False, ports=[(3030, 3000)],
                          env=[("CHIRP_METRICS_URL", "https://your-chirp/metrics/your-link")], data="/var/lib/grafana",
                          after="Open {url3030}."),
}
OSES = [("linux", "Linux"), ("macos", "macOS"), ("windows", "Windows")]


def command(name: str, system: str) -> str:
    c = IMAGES[name]
    desktop, ps = system != "linux", system == "windows"
    lines = [f"docker run -d --name {name if 'aio' not in name else 'chirp'}", "--restart unless-stopped"]
    if c["host"] and not desktop:
        lines += ["--network host"] + c.get("linux_extra", [])
    else:
        lines += [f"-p {a}:{b}" for a, b in c["ports"]]
    if desktop and c.get("amd64"):
        lines.append("--platform linux/amd64")
    for k, v in c["env"]:
        lines.append(f"-e {k}=" + (v["ps" if ps else "sh"] if isinstance(v, dict) else v if re.fullmatch(r"[\w/]+", v) else f'"{v}"'))
    if c.get("port_env") and not desktop:
        lines.append("-e CHIRP_PORT=8768")
    vol = "chirp-data" if c["data"] == "/app/data" else name + "-data"
    lines.append(f"-v {vol if desktop or not c['host'] else '/opt/' + vol}:{c['data']}")
    lines.append(f"joshsalvi/{c['image']}:latest")
    return (" `\n  " if ps else " \\\n  ").join(lines)


def after(c: dict) -> str:
    return c["after"].format(**{f"url{a}": f"<code>http://localhost:{a}</code>" for a, _ in c["ports"]}) + " From another device, use this computer's IP address in place of localhost."


def notes(name: str, system: str) -> list:
    """HTML sentences under a command."""
    c = IMAGES[name]
    out = [after(c)] + ([c["end"]] if c.get("end") else [])
    if system == "linux":
        return out
    app = '<a href="https://www.docker.com/products/docker-desktop/" target="_blank" rel="noopener">Docker Desktop</a>'
    out.insert(0, f"Install {app}, turn on <b>Start Docker Desktop when you sign in</b> in its settings, and keep the computer from sleeping."
               + (" Run this in PowerShell." if system == "windows" else ""))
    if c.get("amd64"):
        out.append("The image is built for Intel and AMD. On an Apple silicon Mac it runs through emulation, which is slower and which we haven't tested."
                   if system == "macos" else "On Windows on Arm it runs through emulation, which we haven't tested.")
    if c.get("desktop_note"):
        out.append(c["desktop_note"])
    return out


def to_html(name: str) -> str:
    c = IMAGES[name]
    tabs = [(k, t, f"<pre><code>{html.escape(command(name, k), quote=False)}</code></pre>\n        <p>{' '.join(notes(name, k))}</p>") for k, t in OSES]
    tabs.append(("unraid", "Unraid", f"<p><b>Apps</b> → search <b>{c['unraid']}</b> → <b>Install</b> → <b>Apply</b>.</p>"))
    if c.get("ha"):
        tabs.append(("ha", "Home Assistant", f"""<p><a class="btn btn-ghost" href="{html.escape(HA_ADD)}" target="_blank" rel="noopener">Add Chirp to Home Assistant ↗</a></p>
        <p>Or by hand: <b>Settings → Apps → Install app → ⋮ → Repositories</b> (Apps were called add-ons before 2026.2), and add <a href="{HA_REPO}" target="_blank" rel="noopener">{HA_REPO}</a>. Then install <b>Chirp Network Bridge</b>. It needs Home Assistant OS, and it's a preview: we haven't tested it on a live Home Assistant yet.</p>"""))
    out = [f'<div class="install" data-install="{name}">']
    for i, (k, t, _) in enumerate(tabs):
        out.append(f'        <input type="radio" name="install-{name}" id="install-{name}-{k}" value="{k}" aria-label="{t}"{" checked" if i == 0 else ""}>')
    out.append('        <div class="os">' + "".join(f'<label for="install-{name}-{k}">{t}</label>' for k, t, _ in tabs) + "</div>")
    out += [f'        <div class="pane">{body}</div>' for _, _, body in tabs]
    return "\n".join(out) + "\n      </div>"


def plain(s: str) -> str:
    s = re.sub(r'<a href="([^"]+)"[^>]*>(.*?)</a>', r"[\2](\1)", s)
    s = re.sub(r"</?b>", "**", s)
    return html.unescape(re.sub(r"</?code>", "`", s))


def to_md(name: str) -> str:
    c, out = IMAGES[name], []
    for k, t in OSES:
        out.append(f"**{t}**{' (PowerShell)' if k == 'windows' else ''}\n\n```{'powershell' if k == 'windows' else 'bash'}\n{command(name, k)}\n```\n\n"
                   + plain(" ".join(notes(name, k))).replace(" Run this in PowerShell.", ""))
    out.append(f"**Unraid:** Apps → search **{c['unraid']}** → Install → Apply.")
    if c.get("ha"):
        out.append(f"**Home Assistant OS (preview, not yet tested on a live install):** [add the Chirp repository]({HA_ADD}), or Settings → Apps → Install app → ⋮ → Repositories and add `{HA_REPO}`. Then install **Chirp Network Bridge**.")
    return "\n\n".join(out)


def fill(path: str, render) -> None:
    p = os.path.join(ROOT, path)
    s = open(p).read()
    new, n = re.subn(r"(<!-- install:([\w-]+) -->\n?).*?(\s*<!-- /install:\2 -->)", lambda m: m[1] + render(m[2]) + m[3], s, flags=re.S)
    if not n:
        raise SystemExit(f"{path}: no install markers")
    if new != s:
        open(p, "w").write(new)
    print("ok", path, n)


if __name__ == "__main__":
    for fork in ("chirp-server", "chirp-server-instances"):
        fill(f"{fork}/frontend/public/setup.html", to_html)
        with open(os.path.join(ROOT, fork, "frontend/src/lib/installCommands.json"), "w") as f:
            json.dump({"bridge": {k: command("chirp-bridge", k) for k, _ in OSES}, "homeAssistant": HA_ADD}, f, indent=1)
            f.write("\n")
    for n in IMAGES:
        fill(f"unraid/dockerhub/{n}.md", to_md)
    fill("chirp-bridge/README.md", to_md)
    fill("chirp-grafana/README.md", to_md)
