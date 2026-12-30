# Chirp Network Bridge

Turns cameras and network microphones you already own into Chirp stations.
It runs on your home network, listens to each camera's audio, and sends only
the moments with sound in them to your Chirp server over HTTPS. No port
forwarding, no GPU; the server identifies the birds.


## Web page (easiest)

Run one bridge, then manage every camera from its page:

<!-- install:chirp-bridge -->
**Linux**

```bash
docker run -d --name chirp-bridge \
  --restart unless-stopped \
  --network host \
  -v /opt/chirp-bridge-data:/data \
  joshsalvi/chirp-bridge:latest
```

Open `http://localhost:8095`. From another device, use this computer's IP address in place of localhost.

**macOS**

```bash
docker run -d --name chirp-bridge \
  --restart unless-stopped \
  -p 8095:8095 \
  -v chirp-bridge-data:/data \
  joshsalvi/chirp-bridge:latest
```

Install [Docker Desktop](https://www.docker.com/products/docker-desktop/), turn on **Start Docker Desktop when you sign in** in its settings, and keep the computer from sleeping. Open `http://localhost:8095`. From another device, use this computer's IP address in place of localhost. **Search this network** can't see past Docker Desktop, so type the camera's address; **Try the usual stream addresses** still works.

**Windows** (PowerShell)

```powershell
docker run -d --name chirp-bridge `
  --restart unless-stopped `
  -p 8095:8095 `
  -v chirp-bridge-data:/data `
  joshsalvi/chirp-bridge:latest
```

Install [Docker Desktop](https://www.docker.com/products/docker-desktop/), turn on **Start Docker Desktop when you sign in** in its settings, and keep the computer from sleeping. Open `http://localhost:8095`. From another device, use this computer's IP address in place of localhost. **Search this network** can't see past Docker Desktop, so type the camera's address; **Try the usual stream addresses** still works.

**Unraid:** Apps → search **Chirp-Bridge** → Install → Apply.

**Home Assistant OS (preview, not yet tested on a live install):** [add the Chirp repository](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fjoshsalvi%2Fchirp), or Settings → Apps → Install app → ⋮ → Repositories and add `https://github.com/joshsalvi/chirp`. Then install **Chirp Network Bridge**.<!-- /install:chirp-bridge -->

1. Open `http://that-computer:8095` and set a password for the page.
2. In Chirp: **Devices → Add a station → Camera or network mic → Make pairing code**. Paste the Chirp address and code into the page (works once, for 15 minutes).
3. Add cameras: name, stream address, **Test address**, **Add camera**. Search the network or try the usual brand paths if you don't know the address.

What the page stores in `/data/bridge.json` (mode 600): the page password (salted PBKDF2 hash), the bridge's Chirp key, and each camera's name, address and station key. Chirp only ever gets names and status. The bridge starts as root only to make `/data` writable, then runs as `nobody`.

`BRIDGE_UI_PORT=0` turns the page off. Cameras from `bridge.yaml` or the environment variables below still work and show on the page as read-only.

## Find a camera's address

    docker run --rm --network host joshsalvi/chirp-bridge --discover          # ONVIF cameras on your network
    docker run --rm joshsalvi/chirp-bridge --find 192.168.1.50 USER PASSWORD  # tries the usual paths, prints the one with audio

## Check a camera

    docker run --rm chirp-bridge --probe "rtsp://user:pass@192.168.1.50:554/stream1"

It reports whether audio is arriving, its level, and what to fix (audio turned
off in the camera's app, or 8 kHz voice audio that cuts off high songbirds).

## Run

    cp bridge.example.yaml config/bridge.yaml   # add cameras and station keys
    docker build -t chirp-bridge .
    docker run -d --name chirp-bridge --restart unless-stopped -v "$PWD/config:/config:ro" chirp-bridge

Each camera pairs as its own station and shows up in the timeline, life list
and alerts like any Chirp station.

## Privacy

Audio stays on your network unless a sound rises above the background. Speech
filtering (drop the clip, keep the bird) is planned for the next release.

## Home Assistant (preview)

Settings → Apps → Install app → ⋮ → Repositories (Apps were called add-ons before 2026.2), add `https://github.com/joshsalvi/chirp`, then install **Chirp Network Bridge**. In its Configuration tab, add each camera (name, stream address, station key; optional `hours` and `duty`). It runs with host networking so `--discover` style lookups and LAN cameras work.

## Upload format

The bridge sends lossless FLAC to servers on Chirp 0.6.5 or later (about 37% of the WAV size; BirdNET results are identical) and WAV to older ones. Set `upload_format: wav` on a camera to force WAV.
