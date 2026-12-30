# Licenses inventory

Every model and third-party component Chirp ships or calls, with the terms
to check before commercial use. "Verify" means not yet confirmed against the
release itself.

| Component | Used for | License | Commercial use | Status |
|---|---|---|---|---|
| BirdNET-Analyzer model weights v2.4 | Bird ID on stations and server | CC BY-NC-SA 4.0 | Not allowed without a separate license from the Cornell Lab / TU Chemnitz | Known constraint; needs a license before any paid product |
| BirdNET v3.x weights | Experimental shadow analysis | Verify | Verify | Verify on the release page before enabling for customers |
| Google Perch v2 | Optional detection model (Settings → Detection) | Apache 2.0 on the Hugging Face releases (cgeorgiaw/Perch, justinchuby/Perch-onnx, tphakala/Perch-v2-Models) | Yes, by those releases | Downloaded from tphakala/Perch-v2-Models, checked by SHA-256; confirm against Google's Kaggle page before a paid launch |
| BirdNET Geomodel 3.0.4 | Where species occur (birds BirdNET 2.4 doesn't know) | Apache 2.0 (tphakala/BirdNET-Geomodel, LICENSE-MODELS.md); earlier releases CC BY-SA 4.0 | Yes | Downloaded at first start, checked by SHA-256; BirdNET's acceptable use policy asks for no poaching or military use |
| birdnetlib | Server-side BirdNET wrapper | Apache 2.0 | Yes | Verify version pinned in requirements.txt |
| FFmpeg | Audio decode, network streams (run as a separate program) | LGPL 2.1+ or GPL, depending on the build | Yes as a separate process; check the build's enabled codecs | Station and server use the OS/Docker package |
| Silero VAD v5.1.2 | Speech check on the Chirp Network Bridge | MIT | Yes | Pinned by SHA-256 in chirp-bridge/Dockerfile |
| onnxruntime | Runs the speech model on the bridge | MIT | Yes | |
| birdnet-go | Not used | CC BY-NC-SA 4.0 | n/a | Clean-room rule: no code copied, ported or adapted. Feature parity (MQTT, overlay, Prometheus, languages) written from its public feature list only |
| tzfpy | Time zone from a site's location | MIT | Yes | Bundled timezone-boundary-builder data is ODbL 1.0 (attribution) |
| pytz | Country for a time zone (units default) | MIT | Yes | |
| paho-mqtt | MQTT / Home Assistant output | EPL 2.0 / EDL 1.0 | Yes; unmodified library, no copyleft obligation on Chirp's code | |
| eBird taxonomy (species names in 43 languages) | Local bird names | eBird Terms of Use | Check before paid use | Fetched at run time, cached per server; not redistributed |
| Grafana OSS 12.4.3 | chirp-grafana and chirp-aio-full dashboard | AGPL-3.0 | Yes as an unmodified separate program; offer its source link | Unmodified upstream image/binaries |
| Prometheus 2.54.1 | Metrics history in chirp-grafana / chirp-aio-full | Apache 2.0 | Yes | |
| Headscale 0.23.0 | Remote station network (chirp-headscale, chirp-aio-full) | BSD-3-Clause | Yes | |
| Caddy 2 + caddy-dns/cloudflare | HTTPS for Headscale | Apache 2.0 | Yes | |
| supervisor | Runs the parts of chirp-aio-full | BSD-style (repoze) | Yes | |
| tflite-runtime / pycoral | Station inference | Apache 2.0 | Yes | |
| Lucide 0.363 icons | Line icons in the web app and on features.html (scripts/feature-icons) | ISC | Yes | |
| Simple Icons 16.42 | Home Assistant, MQTT, Grafana, Prometheus, OBS, Docker, Unraid and Raspberry Pi logos on features.html (scripts/logos) | CC0 for the files; the logos stay their owners' trademarks | Only to say what Chirp works with | |
| React, Vite, Tailwind, Recharts | Web app | MIT | Yes | |
| FastAPI, SQLAlchemy, httpx | Server | MIT / BSD | Yes | |
