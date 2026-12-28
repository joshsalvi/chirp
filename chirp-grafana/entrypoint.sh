#!/bin/sh
# Starts Prometheus (data in /var/lib/grafana/prometheus, kept 90 days) scraping
# CHIRP_METRICS_URL every minute, then Grafana as usual.
set -e
if [ "$(id -u)" = "0" ]; then
  mkdir -p /var/lib/grafana && chown -R grafana:root /var/lib/grafana 2>/dev/null || true
  exec su-exec grafana "$0" "$@"
fi
DATA=/var/lib/grafana/prometheus
mkdir -p "$DATA"
CONF=/tmp/prometheus.yml
URL="${CHIRP_METRICS_URL:-}"
if [ -n "$URL" ]; then
  SCHEME=$(echo "$URL" | sed -E 's#^(https?)://.*#\1#')
  HOSTPORT=$(echo "$URL" | sed -E 's#^https?://([^/]+).*#\1#')
  MPATH=$(echo "$URL" | sed -E 's#^https?://[^/]+(/.*)$#\1#')
  cat > "$CONF" <<Y
global:
  scrape_interval: ${CHIRP_SCRAPE_INTERVAL:-60s}
scrape_configs:
  - job_name: chirp
    scheme: ${SCHEME}
    metrics_path: ${MPATH}
    static_configs:
      - targets: ["${HOSTPORT}"]
        labels: { site: "${CHIRP_SITE_LABEL:-chirp}" }
Y
  echo "[chirp-grafana] scraping ${SCHEME}://${HOSTPORT}/metrics/…"
else
  printf 'global:\n  scrape_interval: 60s\nscrape_configs: []\n' > "$CONF"
  echo "[chirp-grafana] CHIRP_METRICS_URL is empty: set it to the Prometheus link from Chirp's Settings."
fi
/usr/local/bin/prometheus --config.file="$CONF" --storage.tsdb.path="$DATA" \
  --storage.tsdb.retention.time="${CHIRP_RETENTION:-90d}" --web.listen-address=127.0.0.1:9090 \
  --log.level=warn &
exec /run.sh "$@"
