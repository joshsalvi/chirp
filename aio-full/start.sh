#!/bin/sh
# Writes each part's config from the environment, then hands over to supervisord.
set -e
D=/app/data
mkdir -p $D/grafana $D/prometheus $D/headscale $D/caddy $D/bridge /shared /var/run/headscale /etc/headscale
chown -R 1000:1000 $D/grafana $D/prometheus 2>/dev/null || true

# Prometheus: Chirp in this container, by the link from Settings (its path holds the key).
URL="${CHIRP_METRICS_URL:-}"
if [ -n "$URL" ]; then
  MPATH=$(echo "$URL" | sed -E 's#^https?://[^/]+(/.*)$#\1#')
  printf 'global:\n  scrape_interval: 60s\nscrape_configs:\n  - job_name: chirp\n    metrics_path: %s\n    static_configs:\n      - targets: ["127.0.0.1:%s"]\n' "$MPATH" "${CHIRP_PORT:-8765}" > /opt/aio/prometheus.yml
else
  printf 'global:\n  scrape_interval: 60s\nscrape_configs: []\n' > /opt/aio/prometheus.yml
  echo "[aio] CHIRP_METRICS_URL is empty: Grafana shows no data until you set it (Chirp Settings → Prometheus → Make link)."
fi

# Headscale + Caddy only with a domain.
HS=false; CADDY=false
if [ -n "${HEADSCALE_DOMAIN:-}" ]; then
  HS=true
  sed -e "s#^server_url:.*#server_url: https://${HEADSCALE_DOMAIN}#" \
      -e "s#/var/lib/headscale#${D}/headscale#g" \
      -e "s#^metrics_listen_addr:.*#metrics_listen_addr: 127.0.0.1:9091#" /opt/aio/headscale.yaml > /etc/headscale/config.yaml
  export CHIRP_TAILSCALE_LOGIN_SERVER="https://${HEADSCALE_DOMAIN}"
  if [ -n "${CF_API_TOKEN:-}" ]; then
    CADDY=true
    printf '{\n  https_port %s\n  http_port %s\n  auto_https disable_redirects\n}\n' "${CADDY_HTTPS_PORT:-8443}" "${CADDY_HTTP_PORT:-8089}" > /opt/aio/Caddyfile
    printf '%s {\n  tls {\n    dns cloudflare {env.CF_API_TOKEN}\n  }\n  reverse_proxy 127.0.0.1:9877\n}\n' "$HEADSCALE_DOMAIN" >> /opt/aio/Caddyfile
  else
    echo "[aio] HEADSCALE_DOMAIN is set without CF_API_TOKEN: put your own HTTPS proxy in front of port 9877."
  fi
fi
export AIO_HEADSCALE=$HS AIO_CADDY=$CADDY AIO_GRAFANA="${AIO_GRAFANA:-true}"
export BRIDGE_DEFAULT_SERVER="${BRIDGE_DEFAULT_SERVER:-http://127.0.0.1:${CHIRP_PORT:-8765}}"
exec supervisord -n -c /opt/aio/supervisord.conf
