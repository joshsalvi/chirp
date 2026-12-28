# Chirp Grafana

Grafana with a ready-made dashboard for [Chirp](https://hub.docker.com/r/joshsalvi/chirp): detections per hour, species today, top species over 30 days, station status and server load. Prometheus is built in (90 days of history).

```bash
docker run -d --name chirp-grafana -p 3030:3000 \
  -e CHIRP_METRICS_URL="https://your-chirp/metrics/your-link" \
  -v /path/to/chirp-grafana:/var/lib/grafana \
  joshsalvi/chirp-grafana:latest
```

Get the link in Chirp: Settings → MQTT, Home Assistant, OBS and Prometheus → Make link. Open `http://SERVER-IP:3030`, sign in as admin / admin and change the password.

| Setting | Default |
|---|---|
| `CHIRP_METRICS_URL` | required |
| `CHIRP_SITE_LABEL` | Chirp |
| `CHIRP_SCRAPE_INTERVAL` | 60s |
| `CHIRP_RETENTION` | 90d |

Grafana OSS is AGPL-3.0 and Prometheus is Apache-2.0. Source: https://github.com/joshsalvi/chirp
