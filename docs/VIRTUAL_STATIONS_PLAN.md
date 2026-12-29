# Virtual Stations plan

Cameras, NVR restreams and network mics as Chirp stations.

## Decisions (Dec 22, 2026)

- **Topology:** standalone Chirp Network Bridge container on the home network, pushing outbound to ourchirp.com. No port forwarding.
- **Perch v2:** separate inference worker, off by default; only after its license is confirmed (LICENSES-INVENTORY.md).
- **Speech in a clip:** keep the bird detection, drop the audio and spectrogram.
- **Clean room:** nothing from birdnet-go is copied, ported or adapted.

## How it fits

A bridge camera is a normal station: it pairs with its own station key and uploads through the same `/recordings/upload` path as a Pi, with `detections: []`, so the server's BirdNET pass, spectrograms, clips, timeline, life list and alerts all work unchanged. Metadata carries `source_type: virtual_network_station`.

## Milestones

1. **Done (0.1.0):** one RTSP camera to detections in the timeline. FFmpeg reader with TCP → full-stream → UDP fallbacks, probe with no-audio and 8 kHz advice, energy gate (1.2–10 kHz, adaptive floor), 3 s pre-roll, upload.
2. **Done (0.6.1, bridge 0.2.0):** speech check on the bridge (Silero VAD, MIT) with audio silenced on the server and detections kept; Add a camera in Devices and the setup guide; Cameras group in Devices; bridge check-ins. Camera credentials never reach the server: they stay in the bridge's settings at home.
2b. **Done (0.6.2, bridge 0.3.0):** camera state, live level, format and advice in Devices and Add a camera. The iPhone and iPad apps show the same Devices page, so cameras appear there too.
3. **Done (0.6.3, bridge 0.4.0):** ONVIF discovery, brand stream addresses with `--find`, listening hours.
   **Done (0.6.4, bridge 0.5.0):** duty cycle, network microphones documented (any FFmpeg audio stream).
   **Done (0.6.5, bridge 0.6.0):** mDNS discovery (`_rtsp._tcp`) next to ONVIF; Home Assistant add-on preview (not yet installed on a live Home Assistant); FLAC uploads.
   Codec test, 68 recent recordings with detections, BirdNET scores at 0.5 or above:

   | Codec | Size vs 16-bit WAV | Same species list | Missed / extra | Mean score change |
   |---|---|---|---|---|
   | FLAC | 37% | 100% | 0 / 0 | 0.000 |
   | Opus 128k | 15% | 90% | 4 / 3 | 0.024 |
   | Opus 96k | 11% | 85% | 6 / 6 | 0.047 |
   | Opus 64k | 7% | 81% | 10 / 6 | 0.081 |
   | Opus 32k | 4% | 54% | 41 / 5 | 0.336 |

   Decision: FLAC. Opus changes what BirdNET hears even at 128k.
4. **Done (0.7.1.a):** Perch v2 as a choice of detection model, inside the server. Still open: a BirdNET + Perch consensus.

## 0.6.6: bridge web page

One bridge, many cameras, set up from the bridge's page on port 8095. Chirp makes a one-time pairing code (15 minutes); the bridge trades it for a bridge key (a `device_api_keys` entry with kind `bridge`), then creates an ordinary camera key per camera, so each camera pairs and uploads exactly as before. Bridge keys are refused by every station endpoint, and `/install/<code>` only serves Pi codes. Camera addresses never leave the bridge. Devices shows an Open bridge link per camera and a list of bridges (unpair keeps the cameras running).
