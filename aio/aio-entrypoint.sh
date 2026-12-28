#!/bin/sh
# Chirp + bridge. The bridge restarts by itself if it stops; Chirp runs as
# usual through its own entrypoint (it drops to the chirp user). Set
# CHIRP_AIO_BRIDGE=0 to run Chirp alone.
set -e
if [ "${CHIRP_AIO_BRIDGE:-1}" != "0" ]; then
  mkdir -p "$BRIDGE_DATA"
  export BRIDGE_DEFAULT_SERVER="${BRIDGE_DEFAULT_SERVER:-http://127.0.0.1:${CHIRP_PORT:-8765}}"
  ( while true; do
      PYTHONPATH=/opt/chirp-bridge python -m chirp_bridge 2>&1 | sed -u 's/^/[bridge] /'
      echo "[bridge] stopped; starting again in 10 s"; sleep 10
    done ) &
fi
exec /usr/local/bin/docker-entrypoint.sh "$@"
