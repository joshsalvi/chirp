# Chirp

Bird and bat call detection for your yard. Raspberry Pi stations listen and identify birds with BirdNET; this server keeps the recordings, spectrograms, life list, alerts and the web app. It's also the server behind the Chirp iPhone app. Your recordings and data stay on your server.

- **Web app:** recordings with spectrograms, a bird library, life list, statistics, notes, alerts and a daily journal
- **Detection:** BirdNET v3 (default) or 2.4 on the server, Nighthawk night flight calls, bat echolocation
- **Integrations:** brings in sound from BirdWeather stations (PUC, BirdNET-Pi, BirdNET-Go) and Bird Buddy feeders and sightings from Haikubox; submits to iNaturalist; eBird for the Field Guide
- **AI (optional):** second opinions on calls, journals and summaries with your own Anthropic, OpenAI, Gemini or local Ollama key
- **Many sites:** one server can host several sites, each with its own users and database


See every feature at https://ourchirp.com/features.html and how Chirp compares with BirdNET-Pi, BirdWeather, BirdNET-Go and Haikubox at https://ourchirp.com/compare.html.

## Everything BirdNET-Go does, and more

| | BirdNET-Go | Chirp |
|---|:-:|:-:|
| 24/7 realtime analysis | ✓ | ✓ every station, plus a second server pass |
| 6,500+ species | ✓ | ✓ 9,500+ with BirdNET v3; Perch v2 and BirdNET 2.4 optional |
| Local processing, your data on your server | ✓ | ✓ |
| Web UI | ✓ | ✓ web app, PWA and iPhone app |
| Species names in 40+ languages | ✓ | ✓ 43, per site or per device |
| Live audio | ✓ | ✓ live detect from any station |
| BirdWeather | ✓ | ✓ upload and import |
| MQTT / Home Assistant | ✓ | ✓ with auto-discovery sensors |
| OBS overlay, detection log | ✓ | ✓ |
| Prometheus endpoint | ✓ | ✓ plus a Grafana image with a dashboard |
| Low resource, Pi 3 and up | ✓ | ✓ stations on Pi 3/4/5, Coral optional |
| SQLite | ✓ | ✓ one database per site |
| Night flight calls, bats | | ✓ Nighthawk, BatDetect2 |
| Spectrograms, life list, alerts, journals | | ✓ |
| iNaturalist, eBird, Bird Buddy, Haikubox | | ✓ |
| Home cameras and network mics as stations | | ✓ camera bridge |
| Many sites and users on one server | | ✓ |

Built for everyone from tinkerers to birders: a Raspberry Pi and a mic for one yard, or a hosted hub for a club.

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
