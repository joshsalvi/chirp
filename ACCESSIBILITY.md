# Accessibility

Chirp should be usable by anyone who wants to know which birds are around them, including people who use a screen reader, keyboard, larger text or reduced motion.

## What's in place
- **Web app:** buttons and controls have text labels for screen readers; the audio scrubber works with the arrow keys and space bar; animations stop when the system asks for reduced motion; light and dark themes.
- **iPhone apps:** controls carry VoiceOver labels.
- **Sound first:** every detection can be played, so a bird can be identified by ear as well as by its photo or spectrogram.

## Known limits
- Spectrograms and charts are images. Their content (which bird, when, how confident) is also given as text next to them, but the pictures themselves aren't described.
- Some dense screens (the Advanced dashboard, Global Admin) are hard to use at the largest text sizes.
- The station has no screen; it's set up from a computer or phone.

## Reporting a barrier
Open an issue with the [accessibility label](../../issues/new?template=bug_report.yml&labels=accessibility) or use the contact form at [ourchirp.com/support.html](https://ourchirp.com/support.html#contact). Say what you were trying to do, which app or page, and what assistive technology you use. Accessibility problems are treated as bugs.
