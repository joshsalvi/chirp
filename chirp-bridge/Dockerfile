FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY chirp_bridge ./chirp_bridge
USER nobody
ENV CHIRP_BRIDGE_CONFIG=/config/bridge.yaml PYTHONUNBUFFERED=1
ENTRYPOINT ["python", "-m", "chirp_bridge"]
