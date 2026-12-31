# Chirp

Find out which birds live in your yard. Stations listen day and night, this server names the birds with BirdNET and keeps the recordings, and you look at them in a browser or on your iPhone, iPad, Apple Watch or Apple TV.

- **Stations:** a Raspberry Pi and a USB microphone, or a camera you already own. The server sets up the Pi for you and keeps it updated.
- **Birds:** 9,500+ species with BirdNET v3. Google Perch v2 and BirdNET 2.4 are there if you want them, and so are night flight calls and bats.
- **What you get:** recordings with spectrograms, a life list, bird profiles, a field guide for your area, statistics and alerts.
- **Connects to:** Home Assistant, Prometheus and Grafana, OBS, iNaturalist, eBird, BirdWeather, BirdNET-Go, Bird Buddy and Haikubox.
- **AI writing, if you want it:** a daily journal and second opinions, with your own key or a local Ollama.

## How it compares

| | Chirp | BirdNET-Pi | BirdWeather PUC | BirdNET-Go | Haikubox |
|---|:-:|:-:|:-:|:-:|:-:|
| Base cost | $0 + a DIY station | $0 + a Pi | $399 · $499 with bats | $0 + hardware | $199–299 + $59/yr for full features |
| No subscription needed for full features | ✓ | ✓ | ✓ | ✓ |  |
| Your data under your control | ✓ Self-host, or hosted with export anytime | ✓ |  | ✓ |  |
| Species it can name, default model | 9,500+ | 6,522 | 6,522 | 6,522 | 6,000+ |
| Night flight call species | 82 | 0 | 0 | 0 | 0 |
| Bats | ✓ |  | ✓ $499 Bat Edition | ✓ | ✓ Bird + bat model |
| Home cameras and network mics as stations | ✓ | ✓ RTSP |  | ✓ RTSP |  |
| Native apps | iPhone · iPad · Watch · TV |  | iOS · Android |  | iOS · Android |
| Life list with new-species alerts | ✓ | partly | — | ✓ | ✓ |
| Field guide of expected birds by month | ✓ |  |  |  |  |
| Home Assistant (MQTT auto-discovery) | ✓ | partly (Add-on) | partly | ✓ |  |
| iNaturalist submission | ✓ |  |  |  |  |
| eBird export | ✓ |  | — |  |  |
| Many stations in one view | ✓ |  | ✓ | partly | — |
| Many sites and people with roles | ✓ |  | partly |  | partly (Share link) |

We make Chirp, so check our work: the [full comparison](https://ourchirp.com/compare.html) goes line by line, and there's a [tour of the features](https://ourchirp.com/features.html) with screenshots.

Everything is free for personal use: the server, the apps, and a hosted site on ourchirp.com if you'd rather not run a server. No subscription, no ads.

## Quick start

<!-- install:chirp -->
**Linux**

```bash
docker run -d --name chirp \
  --restart unless-stopped \
  --network host \
  -e CHIRP_SECRET_KEY="$(openssl rand -hex 32)" \
  -e CHIRP_GLOBAL_ADMIN_USERNAME=yourname \
  -e CHIRP_AUTH_ENABLED=true \
  -e TZ=America/New_York \
  -e CHIRP_PORT=8768 \
  -v /opt/chirp-data:/app/data \
  joshsalvi/chirp:latest
```

Open `http://localhost:8768`. From another device, use this computer's IP address in place of localhost.

**macOS**

```bash
docker run -d --name chirp \
  --restart unless-stopped \
  -p 8768:8765 \
  --platform linux/amd64 \
  -e CHIRP_SECRET_KEY="$(openssl rand -hex 32)" \
  -e CHIRP_GLOBAL_ADMIN_USERNAME=yourname \
  -e CHIRP_AUTH_ENABLED=true \
  -e TZ=America/New_York \
  -v chirp-data:/app/data \
  joshsalvi/chirp:latest
```

Install [Docker Desktop](https://www.docker.com/products/docker-desktop/), turn on **Start Docker Desktop when you sign in** in its settings, and keep the computer from sleeping. Open `http://localhost:8768`. From another device, use this computer's IP address in place of localhost. The image is built for Intel and AMD. On an Apple silicon Mac it runs through emulation, which is slower and which we haven't tested.

**Windows** (PowerShell)

```powershell
docker run -d --name chirp `
  --restart unless-stopped `
  -p 8768:8765 `
  --platform linux/amd64 `
  -e CHIRP_SECRET_KEY="$((New-Guid).ToString('N'))$((New-Guid).ToString('N'))" `
  -e CHIRP_GLOBAL_ADMIN_USERNAME=yourname `
  -e CHIRP_AUTH_ENABLED=true `
  -e TZ=America/New_York `
  -v chirp-data:/app/data `
  joshsalvi/chirp:latest
```

Install [Docker Desktop](https://www.docker.com/products/docker-desktop/), turn on **Start Docker Desktop when you sign in** in its settings, and keep the computer from sleeping. Open `http://localhost:8768`. From another device, use this computer's IP address in place of localhost. On Windows on Arm it runs through emulation, which we haven't tested.

**Unraid:** Apps → search **Chirp** → Install → Apply.<!-- /install:chirp -->

Open `http://SERVER-IP:8768`, register with the admin username, then pair a station from **Devices**.

| Setting | What it's for |
|---|---|
| `CHIRP_SECRET_KEY` | Signs sign-ins. Any long random string; keep it the same across updates |
| `CHIRP_GLOBAL_ADMIN_USERNAME` | This username becomes the server admin |
| `CHIRP_SERVER_URL` | Public address, used in emails and links (optional) |
| `CHIRP_EBIRD_API_KEY` | Field Guide data (optional, free at ebird.org/api/keygen) |
| `CHIRP_CARTO_KEY` | Map tiles without a watermark (optional, free at carto.com/basemaps/apikey) |
| `CHIRP_TAILSCALE_ENABLED` | `true` to let stations away from home reach the server (see chirp-headscale) |
| `TZ` | Server time zone |

Data lives in `/app/data`: databases, recordings, spectrograms and photos. Put it on a disk with room to grow.

## One container instead

[`joshsalvi/chirp-aio`](https://hub.docker.com/r/joshsalvi/chirp-aio) adds the camera bridge. [`joshsalvi/chirp-aio-full`](https://hub.docker.com/r/joshsalvi/chirp-aio-full) adds the bridge, Grafana and Headscale + Caddy.

## Stations away from home

Add [`joshsalvi/chirp-headscale`](https://hub.docker.com/r/joshsalvi/chirp-headscale) and [`joshsalvi/chirp-caddy`](https://hub.docker.com/r/joshsalvi/chirp-caddy). The Unraid templates and `docker-compose.yml` in the source repo set up all three together.

## Links

- Source and full setup guide: https://github.com/joshsalvi/chirp
- Help: https://ourchirp.com/troubleshooting.html
- Unraid: search **Chirp** in Community Applications

BirdNET models are CC BY-NC-SA 4.0 and Nighthawk is CC BY-NC 4.0: free for non-commercial use with attribution.
