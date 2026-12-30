# chirp-grafana

Grafana with Prometheus inside, already set up for Chirp, with a Chirp dashboard (detections today, species, detections per hour, top species, station check-ins, night audio waiting, server memory).

1. In Chirp: Settings → MQTT, Home Assistant, OBS and Prometheus → Prometheus → **Make link**.
2. Put it in the command for your system (below) and run it.
3. Open http://that-computer:3030 (first sign-in admin / admin, then change it).

<!-- install:chirp-grafana -->
**Linux**

```bash
docker run -d --name chirp-grafana \
  --restart unless-stopped \
  -p 3030:3000 \
  -e CHIRP_METRICS_URL="https://your-chirp/metrics/your-link" \
  -v chirp-grafana-data:/var/lib/grafana \
  joshsalvi/chirp-grafana:latest
```

Open `http://localhost:3030`. From another device, use this computer's IP address in place of localhost.

**macOS**

```bash
docker run -d --name chirp-grafana \
  --restart unless-stopped \
  -p 3030:3000 \
  -e CHIRP_METRICS_URL="https://your-chirp/metrics/your-link" \
  -v chirp-grafana-data:/var/lib/grafana \
  joshsalvi/chirp-grafana:latest
```

Install [Docker Desktop](https://www.docker.com/products/docker-desktop/), turn on **Start Docker Desktop when you sign in** in its settings, and keep the computer from sleeping. Open `http://localhost:3030`. From another device, use this computer's IP address in place of localhost.

**Windows** (PowerShell)

```powershell
docker run -d --name chirp-grafana `
  --restart unless-stopped `
  -p 3030:3000 `
  -e CHIRP_METRICS_URL="https://your-chirp/metrics/your-link" `
  -v chirp-grafana-data:/var/lib/grafana `
  joshsalvi/chirp-grafana:latest
```

Install [Docker Desktop](https://www.docker.com/products/docker-desktop/), turn on **Start Docker Desktop when you sign in** in its settings, and keep the computer from sleeping. Open `http://localhost:3030`. From another device, use this computer's IP address in place of localhost.

**Unraid:** Apps → search **Chirp-Grafana** → Install → Apply.<!-- /install:chirp-grafana -->

| Variable | Default | |
|---|---|---|
| `CHIRP_METRICS_URL` | | The link from Chirp. Its path holds the key, so keep it private. |
| `CHIRP_SCRAPE_INTERVAL` | `60s` | How often Prometheus asks Chirp. |
| `CHIRP_RETENTION` | `90d` | How long Prometheus keeps history (in the same volume). |
| `GF_SECURITY_ADMIN_PASSWORD` | `admin` | Any Grafana setting works as `GF_…`. |
