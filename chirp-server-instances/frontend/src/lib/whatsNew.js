// What's New popup and Changelog summaries. Same file in both forks.
//
// Keep it short:
// - latest: what changed for people since the last popup. An intro of one
//   sentence and at most three items, each one or two sentences.
// - recent: the current minor version (X.Y.Z), one short line per release.
//   Every server release gets a line, developer and server-only ones too.
// - GROUP_SUMMARIES: one line per minor version (0.5.12, 1.3…), shown on
//   the collapsed Changelog card. Add the new minor's line when it starts;
//   when it ends, rewrite it to cover the whole minor and empty `recent`.
// - ERA_SUMMARIES: one line per major version (0.5, 0.4…), shown on the
//   collapsed era card.
//
// WHATS_NEW.version must match the VERSION file (stamp-sw-version.mjs
// checks it). Every server release adds its `recent` line. `popup` changes
// only when `latest` does (set it to that release's version): the popup
// shows once per `popup`, so a fix that leaves `latest` alone doesn't bring
// it back with the same text. WhatsNewModal shows it only when `popup` is
// newer than the version last dismissed.
export const WHATS_NEW = {
  version: '0.9.3.a',
  // The release whose `latest` text this is. The popup shows once per value,
  // so small fixes that don't change `latest` don't bring it back.
  popup: '0.9.3.a',
  title: "What's new in Chirp",
  latest: {
    intro: 'The guides from ourchirp.com are in the app now.',
    sections: [
      {
        heading: 'Learn',
        body: 'Six short guides, on things like reading a spectrogram, telling birds apart by sound and listening for owls. Look for Learn in the menu.',
      },
      {
        heading: 'Stations say what’s wrong',
        body: 'If a station can’t find its microphone, it tells you on the Devices page and starts by itself once one is plugged in.',
      },
      {
        heading: 'Move a station',
        body: 'You can delete a station any time and keep its recordings, then set up the same Raspberry Pi again here or on another site.',
      },
    ],
  },
  recent: [
    { version: '0.9.3.a', summary: 'The Learn guides are in the app now, under Learn in the menu.' },
    { version: '0.9.2.e', summary: 'Small website fixes, and page changes show up right away.' },
    { version: '0.9.2.d', summary: 'The rest of ourchirp.com is rewritten in plainer words.' },
    { version: '0.9.2.c', summary: 'The About page and Learn guides on ourchirp.com are rewritten.' },
    { version: '0.9.2.b', summary: 'The demo has recordings on more days.' },
    { version: '0.9.2.a', summary: 'Stations say when they have no microphone, can join Tailscale by themselves, and can be deleted and set up again anywhere.' },
    { version: '0.9.1.b', summary: 'Setting up a new Raspberry Pi works again, and newer Pis show up in the list.' },
    { version: '0.9.1.a', summary: 'A station you already have can find a new Raspberry Pi on its network and set it up for you.' },
    { version: '0.9.0.c', summary: 'Website pages load properly at any address, and clearer steps for connecting a Pi to ourchirp.com.' },
    { version: '0.9.0.b', summary: 'The journal and the notes on bird pages sound more like a person wrote them.' },
    { version: '0.9.0.a', summary: 'Chirp sets up and updates your Raspberry Pi stations, pages open faster, and Settings search finds everything.' },
    { version: '0.8.1.c', summary: 'A simpler ourchirp.com, and AI notes on bird pages that match the count above them.' },
    { version: '0.8.1.b', summary: 'Setup commands for Linux, macOS, Windows, Unraid and Home Assistant, and bird pages and a comparison page that fit a phone.' },
    { version: '0.8.1.a', summary: 'Share your birds to BirdWeather, and bring in clips from BirdNET-Go (Settings → Integrations).' },
    { version: '0.8.0.b', summary: 'A smaller first page load.' },
    { version: '0.8.0.a', summary: 'Names 9,500+ species instead of 6,500, and hears American Yellow Warblers and Herring Gulls again.' },
    { version: '0.7.1.a', summary: 'Google Perch v2 joins BirdNET v3 and BirdNET 2.4 in Settings → Detection.' },
    { version: '0.7.0.a', summary: 'Recordings open faster, re-analysis always shows the new detections, and renamed feeders keep their names.' },
  ],
}

export const ERA_SUMMARIES = {
  '0.9': 'Stations that set themselves up and stay updated.',
  '0.8': '9,500+ species worldwide.',
  '0.7': 'Cameras and mics as stations, worldwide use, outputs to other apps, and faster recordings.',
  '0.6': 'Virtual Stations: home cameras and network microphones as Chirp stations.',
  '0.5': 'Hosted sites at ourchirp.com, the iPhone app, Live Detect, AI second opinions and a tuned night pipeline.',
  '0.4': 'Bluetooth device setup, bat echolocation and native iPhone push.',
  '0.3': 'AI arrives: Daily Journal, profile summaries and call re-analysis.',
  '0.2': 'Versioning scheme adopted; cache and Field Guide fixes.',
  '0.1': 'The foundation: Pi station, two-stage BirdNET, Docker server and web dashboard.',
  '1': 'The Raspberry Pi station software (chirp-device).',
}

export const GROUP_SUMMARIES = {
  '0.9.3': 'The Learn guides are in the app.',
  '0.9.2': 'Stations that say what’s wrong, connect over Tailscale and move between sites.',
  '0.9.1': 'A station you already have can set up the next one.',
  '0.9.0': 'Chirp sets up and updates your Raspberry Pi stations, pages open faster, Settings search finds everything, and the wording is plainer.',
  '0.8.1': 'Sharing to BirdWeather, importing from BirdNET-Go, and setup commands for every system.',
  '0.8.0': 'About 3,000 more birds, reported only where they occur.',
  '0.7.1': 'Google Perch v2 as a choice of detection model, and corrected species counts.',
  '0.7.0': 'Faster recordings, re-analysis fixes, and feeder names that stay.',
  '0.6.7': 'BirdNET-Go parity and more: MQTT, Prometheus, OBS overlay, 43 languages, worldwide locale, support chat, all-in-one images.',
  '0.6.6': 'Bridge web page: pair once, manage every camera from one place.',
  '0.6.5': 'Bridge: wider camera discovery, Home Assistant add-on, lossless FLAC uploads.',
  '0.6.4': 'Network microphones, recommended cameras, and duty-cycle listening.',
  '0.6.3': 'Find a camera\'s stream address, and listening hours for cameras.',
  '0.6.2': 'Camera status and a live sound level in Devices.',
  '0.6.1': 'Add a camera from Devices, and speech privacy for camera clips.',
  '0.6.0': 'Chirp Network Bridge: a camera or network mic becomes its own station.',
  '0.5.19': 'Chirp Lite, a simple picture-first view, and Chirp for iPhone and iPad on the App Store.',
  '0.5.18': 'Security headers and sign-in limits, Apple TV listen-back, backups fixed, faster pages and Chirp Live on the App Store.',
  '0.5.17': 'BirdWeather stations, app diagnostics, Chirp Live picture packs, smoother ChirpPi Live Detect and an optional Ollama key.',
  '0.5.16': 'Apple TV app, iPad support, theme-matched app icon, night flight call filters, TestFlight sign-up, site traffic, safer hosted sites and the website moved to ourchirp.com only.',
  '0.5.15': 'Troubleshooting page and recent recordings on Apple Watch.',
  '0.5.14': 'BirdNET v3 by default, per-bird AI ratings, Low pitch view, Back and Forward, station hum filter, saved recordings and a tidier Recordings list.',
  '0.5.13': 'BirdNET v3 and Nighthawk night flight calls, station offline alerts, clearer Settings text.',
  '0.5.12': 'Notifications tools, same-day digest, reorganized Settings, fewer false owls, hosted sites, invite codes and station-offline alerts.',
  '0.5.11': 'Notifications tab, iPhone push alerts, read-only viewers, privacy page, first TestFlight builds.',
  '0.5.10': 'Faster deletes, smaller spectrograms, night-caller thresholds, new daily email, iOS 26–27 fixes.',
  '0.5.9': 'Animated Songbird logo, iPhone app permissions and offline page, better owl scoring, FLAC storage.',
  '0.5.8': 'New Songbird logo, sharper AI Second Opinion, steadier Tailscale, app moved to ourchirp.com.',
  '0.5.7': 'AI Enhance, rebuilt AI Second Opinion, Rumble Removed, overnight owl fixes, XVF3800 support.',
  '0.5.6': 'Live Detect overlap and sensitivity, Mic Frequency Response, high-pass filter fix.',
  '0.5.5': 'Remote access via Tailscale and Headscale, site import, Tech Docs page.',
  '0.5.4': 'Saved Live Detect sessions, choose Dashboard cards, database health tools.',
  '0.5.3': 'Life History card, AI Second Opinion for bats and multiple species, mic Listen button.',
  '0.5.2': 'Bird size ruler, bats toggle in Statistics, Tech Docs page.',
  '0.5.1': 'At a Glance card and the missing Cool Facts fixed.',
  '0.5.0': 'AudioMoth recovery, iNaturalist comments, light-theme fixes.',
  '0.4.0': 'Bluetooth WiFi setup, bat detection end to end, native iPhone push.',
  '0.3.0': 'Daily Journal, profile summaries and call re-analysis across four AI providers.',
  '0.2.0': 'Versioning scheme adopted; stale-cache and Field Guide fixes.',
  '0.1.17': 'Bird Buddy and Haikubox integrations; a purge bug that deleted bat recordings fixed.',
  '0.1.16': 'Bat detection wired into recordings.',
  '0.1.15': 'Bat species classifier; a deploy caching bug fixed.',
  '0.1.14': 'Mic-level and changelog display fixes.',
  '0.1.13': 'Photo gallery layout fixes.',
  '0.1.12': 'Range map tabs stop re-fetching.',
  '0.1.11': 'Breeding-season bands on eBird range maps.',
  '0.1.10': 'Range map legends fixed.',
  '0.1.9': 'Three new themes, OLED fix, Dashboard date fix.',
  '0.1.8': 'Haikubox support; Field Guide and Settings fixes.',
  '0.1.7': 'Recordings cleanup, device location defaults.',
  '0.1.6': 'Device audio-test crashes fixed.',
  '0.1.5': 'European species no longer slip through the location filter.',
  '0.1.4': 'eBird export; notification fixes.',
  '0.1.3': 'SSH terminal fixes.',
  '0.1.2': 'iNaturalist and audio pipeline fixes.',
  '0.1.1': 'Settings rework and early fixes.',
  '0.1.0': 'First release: detection, recordings and the life list.',
  '1.3': 'XVF3800 raw mics, owls kept by the location filter, Coral scoring like CPU, night-caller thresholds.',
  '1.2': 'Uploads to several servers, Tailscale, Bluetooth setup install fixes.',
}
