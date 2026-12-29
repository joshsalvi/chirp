# Build a weatherproof station

A DIY outdoor station that runs year-round, from Maine winters to Florida summers, on mains power. It records birds with a low-noise Primo EM272 microphone and, optionally, bats with an AudioMoth.

This is the do-it-yourself build. (Chirp Nest is a separate, ready-made station that's coming later.)

| | |
|---|---|
| **Difficulty** | Moderate. A few solder joints, and mains-to-DC power wiring. |
| **Cost** | About $210–250, not counting the Pi or an AudioMoth you already own. |
| **Time** | An afternoon to build, then a week of testing before final mounting. |

> **Mains power:** if you're not comfortable wiring mains AC, have an electrician do or check Part 5. A mistake there risks fire or shock.

## Design in one minute

- **Two boxes, not one.** The microphones sit in a small *mic head* box, 6–10 ft (2–3 m) away from the Raspberry Pi in a separate *electronics box*. On a test station, a steady ~25.8 kHz tone in bat recordings disappeared once the mics were moved away from the Pi. A higher sample rate didn't fix it. One box looks tidier but picks up the Pi's electrical noise.
- **Heat is the harder problem, not cold.** The EM272 is rated −20 to +60 °C (−4 to 140 °F) and the Pi to about 50 °C ambient. A dark box in direct sun runs 20–35 °C (40–60 °F) above the air temperature. So:
  - use a light-colored enclosure;
  - mount it in shade (under an eave, facing north in the northern hemisphere);
  - thermally pad the Pi to an aluminum wall so the whole box acts as a heatsink.
- **Cold is easy.** A Pi that's always listening keeps itself warm, so it runs fine below freezing. Aluminum also stays tough in hard frost, while ABS plastic gets brittle.
- **Condensation is the real winter failure.** Put silica gel in both boxes and use acoustic vents, which also equalize pressure. Use silicone or EPDM gaskets, not PVC, which stiffens in the cold.

## Part 1: The bird microphone

Use a **Primo EM272Z1** capsule (the Z1 is the 2-wire plug-in-power version), not the older EM172, which is more sensitive to Wi-Fi interference.

> Get the **3.5 mm plug-in-power** version. XLR versions expect 48 V phantom power, which destroys this capsule.

**Option A, no soldering:** a pre-wired MicBooster "Clippy" EM272 with a 3.5 mm plug, about $45–58.

**Option B, solder it:**

| Part | Cost |
|---|---|
| Primo EM272Z1 capsule (MicBooster) | $25–33 |
| 3.5 mm TRS plug | $3–5 |
| Shielded 2-conductor cable, about 6 ft (Mogami 2549) | $8–15 |
| Heat-shrink | about $2 |

1. Check the pinout on the capsule's datasheet: one pad is signal and bias, the other is ground.
2. Slide heat-shrink onto the cable first, then strip about 1 cm of jacket.
3. Tin the pads and wires. Solder the centre conductor to signal and the shield to ground, quickly; electrets dislike heat. A temperature-controlled iron of about 18 W is ideal.
4. At the plug: tip is signal, ring is bias, sleeve is ground.
5. Test with `arecord -d 5 test.wav` and listen. A faint hiss is normal; hum or crackle means a bad joint.

**USB audio interface (required).** The Pi's own audio jack can't record. A Creative Sound Blaster Play! 3 (about $30) or a UGREEN USB audio adapter (about $12–15) supplies the bias voltage this capsule needs.

## Part 2: The bat microphone (optional)

Use an **AudioMoth** (about $70–90) in **USB Microphone** mode, powered over USB so there's no battery to change. Chirp finds it automatically and records at 192 kHz or more.

## Part 3: Keep water out, let sound in

| | What | Cost |
|---|---|---|
| **Good** | An open-cell foam windscreen over the capsule, fine stainless mesh, then nylon stocking stretched over and sealed. Point the capsule down under a small lip. | under $15 |
| **Better** (recommended for wide temperature swings) | GORE acoustic vents (ePTFE, GAW200 series, from Mouser). IP67/68, less than 1 dB loss, and they equalize pressure so the box "breathes" less moisture. | $5–15 |

## Part 4: Two boxes and the cable between them

**Mic head:** a small IP67 junction box (for example TICONN 8.7 × 6.7 × 4.3 in, about $25–30). Use light-colored aluminum instead if it will freeze hard in full exposure. It holds:

- the EM272 and the AudioMoth, each behind its own vent;
- the USB sound card. Keep it here, away from the Pi; if you still hear a tone later, try moving it to the Pi's box;
- optionally, a small powered USB hub, so only one cable runs back;
- 1–2 silica gel packs.

**Electronics box:** a light-colored aluminum outdoor camera housing (for example GledeYeTec 14.5 in, about $45–55). It holds the Pi on standoffs with a thermal pad to the wall, and 2–3 silica gel packs.

**Cable:** start with **6–10 ft (2–3 m)** of separation.

- Up to 16 ft (5 m): a good shielded USB extension.
- Longer: an active USB extension rated for outdoor use.

Pass it through cable glands on both boxes, with a drip loop at each end.

**Mounting the mics through the wall:**

1. Mark the holes.
2. Drill a pilot hole, then open it up with a step bit so aluminum doesn't tear.
3. Fit the vent (peel-and-stick) or the mesh, foam and nylon stack, sealed with silicone.
4. Hold each capsule a few millimetres behind its vent on a small bracket.

## Part 5: Power

1. Use an **outdoor-rated 5 V, 4 A or larger, IP65+ supply**, the kind sold for outdoor LED strips (about $12–18). Mount it in its own small box, not with the electronics.
2. Bring only the **low-voltage DC** into the electronics box, through a cable gland.
3. Plug the supply into an **outdoor GFCI outlet**.
4. Leave a drip loop on every cable before it enters a gland.
5. Check that the supply's rated temperature range covers your winters and summers. Most are −20 to +60 °C; cheap units vary.

## Part 6: Assemble and test

1. Fit both boxes as above and add the silica gel.
2. Run the USB and DC cables through the glands, with drip loops.
3. On the Pi, run `arecord -l`. The USB sound card should be listed, and Chirp finds the AudioMoth on its own.
4. Install the station software ([Device Setup Guide](device-setup.md)) and pair it from **Devices → Add a station**.
5. **Test for a week somewhere you can reach** before mounting it for good:
    - look for condensation on a cold morning;
    - check for dropouts on a hot afternoon;
    - listen to a bat recording for a steady tone near 25.8 kHz.

    If the tone is still there, move the boxes further apart and tell us the distance through Help & Support; it helps narrow down the minimum.

## Parts list

| Part | Cost |
|---|---|
| Primo EM272Z1, or pre-wired Clippy | $25–33, or $45–58 |
| 3.5 mm plug, shielded cable, heat-shrink | $13–22 |
| USB audio interface | $12–30 |
| AudioMoth (optional, for bats) | $70–90 |
| Acoustic vents (GORE recommended) | $5–15 |
| Aluminum electronics box, light color | $45–55 |
| Mic-head box | $25–30 |
| Shielded or active USB extension, 10 ft+ | $15–25 |
| Small powered USB hub (optional) | $8–12 |
| Outdoor 5 V 4 A IP65 supply | $12–18 |
| Thermal pad, silica gel, cable glands, sealant | about $20 |
| **Total** (without Pi and AudioMoth) | **about $210–250** |

For a simpler station that stays under cover, see [Hardware & Edge Device](hardware.md) and [Microphones](microphones.md).
