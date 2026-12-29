# Integrations and outputs

Everything here is in **Settings → Integrations** unless noted. All of it stays on your server; nothing is sent anywhere you didn't configure.

## MQTT and Home Assistant

**Settings → Integrations → MQTT, Home Assistant, OBS and Prometheus.**

| Field | Notes |
|---|---|
| Broker host and port | e.g. `homeassistant.local`, `1883` |
| User and password | optional; the password is stored masked |
| TLS | for brokers on 8883 |
| Topic | default `chirp` |
| Home Assistant discovery | on by default |

Each new bird publishes to `<topic>/<site>/detection` with QoS 1, and the retained topics `<topic>/<site>/last` and `<topic>/<site>/today` carry the latest bird and today's counts. With discovery on, Home Assistant creates four sensors on its own:

- last bird;
- its confidence;
- species today;
- detections today.

**Send a test** publishes one message so you can confirm the broker settings.

On a shared server such as ourchirp.com, brokers at private addresses (192.168.x.x, 10.x.x.x and the like) are refused, because the server can't reach your home network. Self-hosted servers have no such limit. To allow private addresses on a server you run, set `CHIRP_ALLOW_PRIVATE_TARGETS=1`.

## Detection log

Writes one line per bird to `data/logs/detections.log`, or `detections-<site>.log` on multi-site servers. Each line has the time, common name, scientific name, confidence and station. The file rotates at 5 MB. **Show the last lines** displays it in Settings. Use `tail -f` on the file, or point an OBS text source at it.

## OBS overlay

**Make overlay link** creates a private address, `/overlay/<key>`. Add it as an OBS **Browser Source**. It checks for new birds every 5 seconds.

Options go in the address as `?name=value` pairs:

| Option | Values |
|---|---|
| `theme` | `dark` or `light` |
| `n` | birds to show, 1–6 (default 3) |
| `photo` | `0` hides photos |
| `conf` | `0` hides confidence |
| `fade` | minutes before a bird fades (default 30, `0` never) |
| `corner` | `bl` (default), `br`, `tl` or `tr` |
| `scale` | size, e.g. `1.5` |

**Turn off** removes the link.

## Prometheus and Grafana

**Make link** creates `/metrics/<key>`, cached for 15 s. It reports:

- detections and recordings;
- detections today and in the last hour;
- species today;
- top species over 30 days;
- whether each station is online and when it was last seen;
- the night-audio backlog;
- server memory and CPU.

For a ready-made dashboard, run the **Chirp-Grafana** app (`joshsalvi/chirp-grafana`) with `CHIRP_METRICS_URL` set to that link. Prometheus is built in and keeps 90 days (`CHIRP_RETENTION`). Grafana's first sign-in is admin/admin; change it straight away.

## Bird names in 43 languages

**Settings → Appearance → Language.**

- **For everyone on this site:** admins only.
- **On this device:** anyone.

Names come from the eBird taxonomy and are cached in `data/species_names/`. 24 languages cover nearly every species; the rest mostly cover their own region's birds, and missing names stay in English. English names stay in tooltips, searches and exports.

## BirdWeather, BirdNET-Go, iNaturalist, eBird

- **Share to BirdWeather:** every 5 minutes, sends new detections from this site's own stations to a BirdWeather station you add at app.birdweather.com/account/stations. Paste its token, not its number. Options: lowest confidence (70% to start with), one station or all, and the sound (off to start with, because anyone can play it; clips where people were recognized never go). Phone recordings, bats and imported clips aren't sent, and nothing from before it was turned on.
- **Import from BirdWeather:** every 15 minutes, brings in the sound from a BirdWeather station (PUC, BirdNET-Pi, BirdNET-Go) and analyzes it. Use a different station from the one you share to.
- **BirdNET-Go:** every 5 minutes, brings in its saved clips over its read API and analyzes them. Enter its address (`http://192.168.1.20:8080`). Each source becomes a station; what BirdNET-Go heard is kept in the notes; birds within 5 seconds of each other are one recording. A server shared by several sites can't reach home addresses, so on ourchirp.com go through BirdWeather, or set `CHIRP_ALLOW_PRIVATE_TARGETS=1` on a server where you trust every site's admins. Tested with BirdNET-Go 20260823.
- **iNaturalist:** submit a recording as a sound observation from its page. Needs an iNaturalist token.
- **eBird:** on the Life List, download **CSV (eBird format)** and import it into eBird.

## Bird Buddy, Haikubox, cameras

- **Bird Buddy:** feeder photos and sightings appear next to your recordings.
- **Haikubox:** detections are imported to `/haikubox`.
- **Cameras and network mics:** the **Chirp-Bridge** app turns RTSP cameras and network microphones into stations. Its page is on port 8095. The **Chirp-AIO** image includes it.

## Help & Support

**Account → Help & Support** sends a message to the Chirp team. You can attach up to 3 files (10 MB each), an app diagnostics file, or a server log summary. The summary is shown for editing before it's sent, with keys, tokens, passwords, email addresses and IP addresses removed. Replies appear in the same place. Servers other than ourchirp.com pass messages through to it.
