FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Silero VAD v5.1.2 (MIT) for the speech check, pinned by hash.
RUN mkdir -p /app/models && python -c "import urllib.request; urllib.request.urlretrieve('https://raw.githubusercontent.com/snakers4/silero-vad/v5.1.2/src/silero_vad/data/silero_vad.onnx', '/app/models/silero_vad.onnx')" \
 && echo "2623a2953f6ff3d2c1e61740c6cdb7168133479b267dfef114a4a3cc5bdd788f  /app/models/silero_vad.onnx" | sha256sum -c -
COPY chirp_bridge ./chirp_bridge
USER nobody
ENV CHIRP_BRIDGE_CONFIG=/config/bridge.yaml PYTHONUNBUFFERED=1 PYTHONPATH=/app
ENTRYPOINT ["python", "-m", "chirp_bridge"]
