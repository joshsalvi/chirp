# Licenses inventory

Every model and third-party component Chirp ships or calls, with the terms
to check before commercial use. "Verify" means not yet confirmed against the
release itself.

| Component | Used for | License | Commercial use | Status |
|---|---|---|---|---|
| BirdNET-Analyzer model weights v2.4 | Bird ID on stations and server | CC BY-NC-SA 4.0 | Not allowed without a separate license from the Cornell Lab / TU Chemnitz | Known constraint; needs a license before any paid product |
| BirdNET v3.x weights | Experimental shadow analysis | Verify | Verify | Verify on the release page before enabling for customers |
| Google Perch v2 | Planned second model | Reported Apache 2.0 | Verify | Verify the Kaggle/GitHub release license and its dependencies before integrating |
| birdnetlib | Server-side BirdNET wrapper | Apache 2.0 | Yes | Verify version pinned in requirements.txt |
| FFmpeg | Audio decode, network streams (run as a separate program) | LGPL 2.1+ or GPL, depending on the build | Yes as a separate process; check the build's enabled codecs | Station and server use the OS/Docker package |
| Silero VAD v5.1.2 | Speech check on the Chirp Network Bridge | MIT | Yes | Pinned by SHA-256 in chirp-bridge/Dockerfile |
| onnxruntime | Runs the speech model on the bridge | MIT | Yes | |
| birdnet-go | Not used | CC BY-NC-SA 4.0 | n/a | Clean-room rule: no code copied, ported or adapted |
| tflite-runtime / pycoral | Station inference | Apache 2.0 | Yes | |
| React, Vite, Tailwind, Recharts | Web app | MIT | Yes | |
| FastAPI, SQLAlchemy, httpx | Server | MIT / BSD | Yes | |
