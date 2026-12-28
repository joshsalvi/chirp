# chirp-aio: Chirp and the Chirp Network Bridge in one container.
# Built by CI after joshsalvi/chirp:<version> (context: the repo root).
ARG CHIRP_VERSION=latest
FROM joshsalvi/chirp:${CHIRP_VERSION}
USER root
COPY chirp-bridge/chirp_bridge /opt/chirp-bridge/chirp_bridge
# Silero VAD v5.1.2 (MIT) for the bridge's speech check, pinned by hash.
RUN mkdir -p /opt/chirp-bridge/models && for i in 1 2 3 4 5; do python -c "import urllib.request; urllib.request.urlretrieve('https://raw.githubusercontent.com/snakers4/silero-vad/v5.1.2/src/silero_vad/data/silero_vad.onnx', '/opt/chirp-bridge/models/silero_vad.onnx')" && break; echo "model download failed, retry $i"; sleep $((i * 10)); done \
 && echo "2623a2953f6ff3d2c1e61740c6cdb7168133479b267dfef114a4a3cc5bdd788f  /opt/chirp-bridge/models/silero_vad.onnx" | sha256sum -c -
COPY aio/aio-entrypoint.sh /usr/local/bin/aio-entrypoint.sh
RUN chmod +x /usr/local/bin/aio-entrypoint.sh
ENV CHIRP_AIO=1 BRIDGE_DATA=/app/data/bridge BRIDGE_UI_PORT=8095 \
    CHIRP_VAD_MODEL=/opt/chirp-bridge/models/silero_vad.onnx CHIRP_BRIDGE_CONFIG=/app/data/bridge/bridge.yaml
EXPOSE 8765 8095
ENTRYPOINT ["/usr/local/bin/aio-entrypoint.sh"]
CMD ["python", "-m", "app.main"]
