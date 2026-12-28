# chirp-aio-full: Chirp, the bridge, Prometheus + Grafana (Chirp dashboard),
# and Headscale + Caddy for reaching stations outside your network. One
# container; supervisord runs each part. Headscale and Caddy start only when
# HEADSCALE_DOMAIN is set (Caddy also needs CF_API_TOKEN for the certificate).
ARG CHIRP_VERSION=latest
FROM headscale/headscale:0.23.0 AS hs
FROM caddy:2-builder AS caddyb
RUN xcaddy build --with github.com/caddy-dns/cloudflare
FROM prom/prometheus:v2.54.1 AS prom
FROM grafana/grafana-oss:12.4.3-ubuntu AS graf
FROM joshsalvi/chirp-aio:${CHIRP_VERSION}
USER root
COPY --from=hs / /hs-src/
RUN HS=$(find /hs-src -maxdepth 6 -type f -iname headscale | head -1) && cp "$HS" /usr/local/bin/headscale && chmod +x /usr/local/bin/headscale && rm -rf /hs-src && headscale version
COPY --from=caddyb /usr/bin/caddy /usr/local/bin/caddy
COPY --from=prom /bin/prometheus /usr/local/bin/prometheus
COPY --from=graf /usr/share/grafana /usr/share/grafana
RUN pip install --no-cache-dir "supervisor>=4.2" && /usr/share/grafana/bin/grafana --version | head -1 && caddy version
COPY chirp-server-instances/headscale/config.yaml /opt/aio/headscale.yaml
COPY chirp-server-instances/headscale/derp-fallback.yaml /etc/headscale/derp-fallback.yaml
COPY chirp-server-instances/headscale/api-wrapper.py /etc/headscale/api-wrapper.py
COPY chirp-grafana/provisioning/ /opt/aio/grafana/provisioning/
COPY chirp-grafana/dashboards/ /opt/aio/grafana/dashboards/
COPY aio-full/supervisord.conf /opt/aio/supervisord.conf
COPY aio-full/start.sh /usr/local/bin/aio-full.sh
COPY aio-full/headscale-init.sh /opt/aio/headscale-init.sh
RUN chmod +x /usr/local/bin/aio-full.sh
ENV GF_PATHS_HOME=/usr/share/grafana GF_PATHS_DATA=/app/data/grafana GF_PATHS_PROVISIONING=/opt/aio/grafana/provisioning \
    GF_DASHBOARDS_DEFAULT_HOME_DASHBOARD_PATH=/opt/aio/grafana/dashboards/chirp.json GF_SERVER_HTTP_PORT=3000 \
    GF_ANALYTICS_REPORTING_ENABLED=false GF_ANALYTICS_CHECK_FOR_UPDATES=false GF_NEWS_NEWS_FEED_ENABLED=false
EXPOSE 8765 8095 3000 9877 8443
ENTRYPOINT ["/usr/local/bin/aio-full.sh"]
