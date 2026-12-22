# Chirp Network Bridge

Turns cameras and network microphones you already own into [Chirp](https://ourchirp.com) stations. It runs on your home network, listens to each camera's audio, and sends only the moments with sound in them to your Chirp server over HTTPS. No port forwarding, no GPU: the server identifies the birds.

## One camera

    docker run -d --name chirp-bridge --restart unless-stopped \
      -e CHIRP_SERVER_URL=https://ourchirp.com \
      -e CAMERA_NAME="Backyard camera" \
      -e CAMERA_URL="rtsp://user:pass@192.168.1.50:554/stream1" \
      -e STATION_KEY=your-station-key \
      joshsalvi/chirp-bridge

Make the station key in Chirp: Settings → Devices → Add a station.

## Several cameras

Mount a `bridge.yaml` at `/config/bridge.yaml` (example in the [source repo](https://github.com/joshsalvi/chirp/tree/main/chirp-bridge)).

## Find a camera's address

    docker run --rm --network host joshsalvi/chirp-bridge --discover          # ONVIF cameras on your network
    docker run --rm joshsalvi/chirp-bridge --find 192.168.1.50 USER PASSWORD  # tries the usual paths, prints the one with audio

## Check a camera first

    docker run --rm joshsalvi/chirp-bridge --probe "rtsp://user:pass@192.168.1.50:554/stream1"

Reports whether audio is arriving and what to fix if not (audio turned off in the camera's app, or 8 kHz voice audio that cuts off high-pitched birds).
