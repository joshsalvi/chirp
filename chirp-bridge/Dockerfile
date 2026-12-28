FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Silero VAD v5.1.2 (MIT) for the speech check, pinned by hash.
RUN mkdir -p /app/models && for i in 1 2 3 4 5; do python -c "import urllib.request; urllib.request.urlretrieve('https://raw.githubusercontent.com/snakers4/silero-vad/v5.1.2/src/silero_vad/data/silero_vad.onnx', '/app/models/silero_vad.onnx')" && break; echo "model download failed, retry $i"; sleep $((i * 10)); done \
 && echo "2623a2953f6ff3d2c1e61740c6cdb7168133479b267dfef114a4a3cc5bdd788f  /app/models/silero_vad.onnx" | sha256sum -c -
COPY chirp_bridge ./chirp_bridge
# Starts as root only to make /data writable, then runs as nobody (chirp_bridge/__main__.py).
ENV CHIRP_BRIDGE_CONFIG=/config/bridge.yaml BRIDGE_DATA=/data BRIDGE_UI_PORT=8095 PYTHONUNBUFFERED=1 PYTHONPATH=/app
VOLUME /data
EXPOSE 8095/tcp
ENTRYPOINT ["python", "-m", "chirp_bridge"]
