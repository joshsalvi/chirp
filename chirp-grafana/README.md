# chirp-grafana

Grafana with Prometheus inside, already set up for Chirp, with a Chirp dashboard (detections today, species, detections per hour, top species, station check-ins, night audio waiting, server memory).

1. In Chirp: Settings → MQTT, Home Assistant, OBS and Prometheus → Prometheus → **Make link**.
2. Run:

       docker run -d --name chirp-grafana -p 3000:3000 \
         -e CHIRP_METRICS_URL='https://ourchirp.com/metrics/…' \
         -v /path/to/chirp-grafana:/var/lib/grafana joshsalvi/chirp-grafana

3. Open http://that-computer:3000 (first sign-in admin / admin, then change it).

| Variable | Default | |
|---|---|---|
| `CHIRP_METRICS_URL` | | The link from Chirp. Its path holds the key, so keep it private. |
| `CHIRP_SCRAPE_INTERVAL` | `60s` | How often Prometheus asks Chirp. |
| `CHIRP_RETENTION` | `90d` | How long Prometheus keeps history (in the same volume). |
| `GF_SECURITY_ADMIN_PASSWORD` | `admin` | Any Grafana setting works as `GF_…`. |
