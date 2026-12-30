# Chirp Network Bridge

Turns cameras and network microphones you already own into [Chirp](https://ourchirp.com) stations. It runs on your home network, listens to each camera's audio, and sends only the moments with sound in them to your Chirp server over HTTPS. No port forwarding, no GPU: the server identifies the birds.

## Run it

Run one bridge, then manage every camera from its page.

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

Open the page, set a password, then pair it: in Chirp, Devices → Add a station → Camera or network mic → **Make pairing code**.

## One camera, without the page

    docker run -d --name chirp-bridge --restart unless-stopped \
      -e CHIRP_SERVER_URL=https://ourchirp.com \
      -e CAMERA_NAME="Backyard camera" \
      -e CAMERA_URL="rtsp://user:pass@192.168.1.50:554/stream1" \
      -e STATION_KEY=your-station-key \
      joshsalvi/chirp-bridge

Make the station key in Chirp: Settings → Devices → Add a station.

## Several cameras

Mount a `bridge.yaml` at `/config/bridge.yaml` (example in the [source repo](https://github.com/joshsalvi/chirp/tree/main/chirp-bridge)).

## Find a camera's address

    docker run --rm --network host joshsalvi/chirp-bridge --discover          # ONVIF cameras on your network
    docker run --rm joshsalvi/chirp-bridge --find 192.168.1.50 USER PASSWORD  # tries the usual paths, prints the one with audio

## Check a camera first

    docker run --rm joshsalvi/chirp-bridge --probe "rtsp://user:pass@192.168.1.50:554/stream1"

Reports whether audio is arriving and what to fix if not (audio turned off in the camera's app, or 8 kHz voice audio that cuts off high-pitched birds).
