# Chirp AIO

[Chirp](https://hub.docker.com/r/joshsalvi/chirp) and the [Chirp Network Bridge](https://hub.docker.com/r/joshsalvi/chirp-bridge) in one container. Home cameras and network mics become stations next to your Raspberry Pis, with no second container to set up. The bridge pairs with this Chirp by itself.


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
