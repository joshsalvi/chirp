# Chirp AIO

[Chirp](https://hub.docker.com/r/joshsalvi/chirp) and the [Chirp Network Bridge](https://hub.docker.com/r/joshsalvi/chirp-bridge) in one container. Home cameras and network mics become stations next to your Raspberry Pis, with no second container to set up. The bridge pairs with this Chirp by itself.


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

<!-- install:chirp-aio -->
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
  joshsalvi/chirp-aio:latest
```

Chirp is at `http://localhost:8768` and the camera bridge at `http://localhost:8095`. From another device, use this computer's IP address in place of localhost.

**macOS**

```bash
docker run -d --name chirp \
  --restart unless-stopped \
  -p 8768:8765 \
  -p 8095:8095 \
  --platform linux/amd64 \
  -e CHIRP_SECRET_KEY="$(openssl rand -hex 32)" \
  -e CHIRP_GLOBAL_ADMIN_USERNAME=yourname \
  -e CHIRP_AUTH_ENABLED=true \
  -e TZ=America/New_York \
  -v chirp-data:/app/data \
  joshsalvi/chirp-aio:latest
```

Install [Docker Desktop](https://www.docker.com/products/docker-desktop/), turn on **Start Docker Desktop when you sign in** in its settings, and keep the computer from sleeping. Chirp is at `http://localhost:8768` and the camera bridge at `http://localhost:8095`. From another device, use this computer's IP address in place of localhost. The image is built for Intel and AMD. On an Apple silicon Mac it runs through emulation, which is slower and which we haven't tested.

**Windows** (PowerShell)

```powershell
docker run -d --name chirp `
  --restart unless-stopped `
  -p 8768:8765 `
  -p 8095:8095 `
  --platform linux/amd64 `
  -e CHIRP_SECRET_KEY="$((New-Guid).ToString('N'))$((New-Guid).ToString('N'))" `
  -e CHIRP_GLOBAL_ADMIN_USERNAME=yourname `
  -e CHIRP_AUTH_ENABLED=true `
  -e TZ=America/New_York `
  -v chirp-data:/app/data `
  joshsalvi/chirp-aio:latest
```

Install [Docker Desktop](https://www.docker.com/products/docker-desktop/), turn on **Start Docker Desktop when you sign in** in its settings, and keep the computer from sleeping. Chirp is at `http://localhost:8768` and the camera bridge at `http://localhost:8095`. From another device, use this computer's IP address in place of localhost. On Windows on Arm it runs through emulation, which we haven't tested.

**Unraid:** Apps → search **Chirp-AIO** → Install → Apply.<!-- /install:chirp-aio -->

- Chirp: `http://SERVER-IP:8768`
- Camera bridge: `http://SERVER-IP:8095` (or Devices → Add a station → Camera)

Everything from the `chirp` image works the same. `CHIRP_AIO_BRIDGE=0` runs Chirp alone; `BRIDGE_UI_PORT` moves the bridge page. Bridge data lives in `/app/data/bridge`.

Source: https://github.com/joshsalvi/chirp · BirdNET models CC BY-NC-SA 4.0, Nighthawk CC BY-NC 4.0 (non-commercial).
