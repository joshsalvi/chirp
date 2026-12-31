# Chirp AIO Full

The whole Chirp stack in one container:

- **Chirp**: server and web app
- **Camera bridge**: home cameras and network mics as stations (port 8095)
- **Grafana + Prometheus**: a ready-made Chirp dashboard with 90 days of history (port 3000)
- **Headscale + Caddy**: stations anywhere in the world reach your server (only when you set a domain)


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

<!-- install:chirp-aio-full -->
**Linux**

```bash
docker run -d --name chirp \
  --restart unless-stopped \
  --network host \
  --cap-add NET_ADMIN --device /dev/net/tun \
  -e CHIRP_SECRET_KEY="$(openssl rand -hex 32)" \
  -e CHIRP_GLOBAL_ADMIN_USERNAME=yourname \
  -e CHIRP_AUTH_ENABLED=true \
  -e TZ=America/New_York \
  -e CHIRP_PORT=8768 \
  -v /opt/chirp-data:/app/data \
  joshsalvi/chirp-aio-full:latest
```

Chirp is at `http://localhost:8768`, the camera bridge at `http://localhost:8095` and Grafana at `http://localhost:3000`. From another device, use this computer's IP address in place of localhost. For the dashboard, choose **Make link** in Chirp under **Settings → MQTT, Home Assistant, OBS and Prometheus**, add it to the command as `-e CHIRP_METRICS_URL="the link"`, and run `docker rm -f chirp` and the command again.

**macOS**

```bash
docker run -d --name chirp \
  --restart unless-stopped \
  -p 8768:8765 \
  -p 8095:8095 \
  -p 3000:3000 \
  --platform linux/amd64 \
  -e CHIRP_SECRET_KEY="$(openssl rand -hex 32)" \
  -e CHIRP_GLOBAL_ADMIN_USERNAME=yourname \
  -e CHIRP_AUTH_ENABLED=true \
  -e TZ=America/New_York \
  -v chirp-data:/app/data \
  joshsalvi/chirp-aio-full:latest
```

Install [Docker Desktop](https://www.docker.com/products/docker-desktop/), turn on **Start Docker Desktop when you sign in** in its settings, and keep the computer from sleeping. Chirp is at `http://localhost:8768`, the camera bridge at `http://localhost:8095` and Grafana at `http://localhost:3000`. From another device, use this computer's IP address in place of localhost. For the dashboard, choose **Make link** in Chirp under **Settings → MQTT, Home Assistant, OBS and Prometheus**, add it to the command as `-e CHIRP_METRICS_URL="the link"`, and run `docker rm -f chirp` and the command again. The image is built for Intel and AMD. On an Apple silicon Mac it runs through emulation, which is slower and which we haven't tested. Stations away from home (Headscale and Caddy) need Linux or Unraid.

**Windows** (PowerShell)

```powershell
docker run -d --name chirp `
  --restart unless-stopped `
  -p 8768:8765 `
  -p 8095:8095 `
  -p 3000:3000 `
  --platform linux/amd64 `
  -e CHIRP_SECRET_KEY="$((New-Guid).ToString('N'))$((New-Guid).ToString('N'))" `
  -e CHIRP_GLOBAL_ADMIN_USERNAME=yourname `
  -e CHIRP_AUTH_ENABLED=true `
  -e TZ=America/New_York `
  -v chirp-data:/app/data `
  joshsalvi/chirp-aio-full:latest
```

Install [Docker Desktop](https://www.docker.com/products/docker-desktop/), turn on **Start Docker Desktop when you sign in** in its settings, and keep the computer from sleeping. Chirp is at `http://localhost:8768`, the camera bridge at `http://localhost:8095` and Grafana at `http://localhost:3000`. From another device, use this computer's IP address in place of localhost. For the dashboard, choose **Make link** in Chirp under **Settings → MQTT, Home Assistant, OBS and Prometheus**, add it to the command as `-e CHIRP_METRICS_URL="the link"`, and run `docker rm -f chirp` and the command again. On Windows on Arm it runs through emulation, which we haven't tested. Stations away from home (Headscale and Caddy) need Linux or Unraid.

**Unraid:** Apps → search **Chirp-AIO-Full** → Install → Apply.<!-- /install:chirp-aio-full -->

Grafana's first sign-in is admin / admin; change it.

| Setting | What it's for |
|---|---|
| `CHIRP_METRICS_URL` | Chirp's metrics link, for the Grafana dashboard |
| `AIO_GRAFANA` | `false` skips Grafana and Prometheus |
| `HEADSCALE_DOMAIN` | e.g. `headscale.example.com`; starts Headscale and turns on Tailscale for Chirp |
| `CF_API_TOKEN` | Cloudflare token (Zone DNS edit) so Caddy gets the certificate |
| `CADDY_HTTPS_PORT` | Default 8443; forward your router's 443 here |

Source: https://github.com/joshsalvi/chirp · BirdNET models CC BY-NC-SA 4.0, Nighthawk CC BY-NC 4.0 (non-commercial).
