# Security policy

## Reporting a vulnerability
Please report security problems privately, not in a public issue.

- On GitHub: the **Security** tab → **Report a vulnerability**.
- Or: the contact form at [ourchirp.com/support.html](https://ourchirp.com/support.html#contact), starting the message with "Security".

Include what's affected (server, station, which app), the version, and steps to reproduce. You'll get a reply within a few days. Please give us a reasonable time to fix the problem before you share details publicly; you'll be credited in the changelog unless you'd rather not be.

## Supported versions
Fixes go into the newest release only. Update the server (`docker compose pull && docker compose up -d`) and stations (see the setup guide) to stay covered.

## In scope
- The Chirp server (both `chirp-server-instances` and `chirp-server`) and its API
- The station software in `chirp-device`
- The hosted site at ourchirp.com
- The Chirp, Chirp Lite and Chirp Live apps

Out of scope: problems that need someone already signed in as an admin of that server, denial of service by flooding, and reports from automated scanners with no demonstrated impact.

## Good to know when you run your own server
- Set a long random `CHIRP_SECRET_KEY` (at least 32 characters). It signs every sign-in.
- Put the server behind HTTPS (a reverse proxy or a Cloudflare tunnel) before opening it to the internet.
- Device keys are like passwords: give each station its own and delete keys you no longer use.
