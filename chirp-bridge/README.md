# Chirp Network Bridge

Turns cameras and network microphones you already own into Chirp stations.
It runs on your home network, listens to each camera's audio, and sends only
the moments with sound in them to your Chirp server over HTTPS. No port
forwarding, no GPU; the server identifies the birds.

## Find a camera's address

    docker run --rm --network host joshsalvi/chirp-bridge --discover          # ONVIF cameras on your network
    docker run --rm joshsalvi/chirp-bridge --find 192.168.1.50 USER PASSWORD  # tries the usual paths, prints the one with audio

## Check a camera

    docker run --rm chirp-bridge --probe "rtsp://user:pass@192.168.1.50:554/stream1"

It reports whether audio is arriving, its level, and what to fix (audio turned
off in the camera's app, or 8 kHz voice audio that cuts off high songbirds).

## Run

    cp bridge.example.yaml config/bridge.yaml   # add cameras and station keys
    docker build -t chirp-bridge .
    docker run -d --name chirp-bridge --restart unless-stopped -v "$PWD/config:/config:ro" chirp-bridge

Each camera pairs as its own station and shows up in the timeline, life list
and alerts like any Chirp station.

## Privacy

Audio stays on your network unless a sound rises above the background. Speech
filtering (drop the clip, keep the bird) is planned for the next release.

## Home Assistant (preview)

Settings → Add-ons → Add-on Store → ⋮ → Repositories, add `https://github.com/joshsalvi/chirp`, then install **Chirp Network Bridge**. In its Configuration tab, add each camera (name, stream address, station key; optional `hours` and `duty`). It runs with host networking so `--discover` style lookups and LAN cameras work.

## Upload format

The bridge sends lossless FLAC to servers on Chirp 0.6.5 or later (about 37% of the WAV size; BirdNET results are identical) and WAV to older ones. Set `upload_format: wav` on a camera to force WAV.
