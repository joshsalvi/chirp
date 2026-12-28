# chirp-grafana: Grafana with Prometheus inside, already pointed at Chirp,
# and a Chirp dashboard. Set CHIRP_METRICS_URL to the link from Chirp:
# Settings → MQTT, Home Assistant, OBS and Prometheus → Prometheus → Make link.
FROM prom/prometheus:v2.54.1 AS prom
FROM grafana/grafana-oss:12.4.3
USER root
COPY --from=prom /bin/prometheus /usr/local/bin/prometheus
COPY provisioning/ /etc/grafana/provisioning/
COPY dashboards/ /var/lib/chirp-dashboards/
COPY entrypoint.sh /usr/local/bin/chirp-grafana.sh
RUN apk add --no-cache su-exec && chmod +x /usr/local/bin/chirp-grafana.sh && /usr/local/bin/prometheus --version | head -1
ENV GF_DASHBOARDS_DEFAULT_HOME_DASHBOARD_PATH=/var/lib/chirp-dashboards/chirp.json \
    GF_ANALYTICS_REPORTING_ENABLED=false GF_ANALYTICS_CHECK_FOR_UPDATES=false GF_NEWS_NEWS_FEED_ENABLED=false
# Starts as root only to make /var/lib/grafana writable (Unraid creates it as root), then runs as grafana.
EXPOSE 3000
ENTRYPOINT ["/usr/local/bin/chirp-grafana.sh"]
