#!/usr/bin/env python3
"""The Learn pages at ourchirp.com/learn (ourchirp.com only).

    python scripts/learn-pages.py chirp-server-instances/frontend/public

Writes learn.html and learn/*.html, and the same guides for the Learn page
inside the app (both forks' lib/learnGuides.json and assets/learn/). Run it before site-nav.py and
seo-pages.py, which add the menu, titles and structured data. The pages live
one folder down, so every address here starts with a slash.
"""
import html
import json
import re
import shutil
import sys
from pathlib import Path

VERSION = (Path(__file__).parents[1] / "chirp-server-instances" / "VERSION").read_text().strip()


def img(name, alt, caption="", wide=False):
    cap = f"<figcaption>{caption}</figcaption>" if caption else ""
    return (f'<figure class="pic{" wide" if wide else ""}"><img loading="lazy" decoding="async" '
            f'src="/about-img/{name}.webp?v={VERSION}" alt="{alt}">{cap}</figure>')


def spec(name, alt):
    return f'<img class="spec" loading="lazy" decoding="async" width="600" height="260" src="/about-img/spec-{name}.webp?v={VERSION}" alt="{alt}">'


OWLS = (img("spec-great-horned", "Spectrogram of a Great Horned Owl: four level bars at about 300 Hz", "Great Horned Owl, 94%. Four soft hoots, all at about 300 Hz.", wide=True)
        + "\n" + img("spec-barred", "Spectrogram of a Barred Owl: a run of hoots that climbs and then slides down", "Barred Owl, 94%. The hoots climb to about 600 Hz, and the last one slides away at the end.", wide=True))

FLOW = """<svg class="flow" viewBox="0 0 760 120" role="img" aria-label="The station sends recordings to the server, and the apps show what it heard">
<g fill="none" stroke="#fbbf24" stroke-width="2.5" stroke-dasharray="6 8" stroke-linecap="round"><path d="M206 60H270"/><path d="M490 60H554"/></g>
<g fill="#13261a" stroke="rgba(245,239,230,.16)"><rect x="4" y="16" width="194" height="88" rx="18"/><rect x="282" y="16" width="200" height="88" rx="18"/><rect x="562" y="16" width="194" height="88" rx="18"/></g>
<g font-family="-apple-system, Segoe UI, sans-serif" fill="#f5efe6" text-anchor="middle"><g font-size="18" font-weight="600"><text x="101" y="55">Station</text><text x="382" y="55">Server</text><text x="659" y="55">Apps</text></g>
<g font-size="13.5" fill="#9fb0a2"><text x="101" y="80">a Pi and a microphone</text><text x="382" y="80">mine or yours</text><text x="659" y="80">phone, browser, TV</text></g></g></svg>"""

ARTICLES = [
 dict(slug="backyard-bird-listening-station", date="2026-12-31",
  title="Build a backyard bird listening station with a Raspberry Pi", head="Building a listening station for your yard",
  card="The parts to get and where to put the microphone, plus the setup steps.",
  desc="How to build a backyard bird listening station: the parts you need and the ones you don't, where to put the microphone, and how to set up the Raspberry Pi.",
  image="15-devices",
  lede="A station is a Raspberry Pi with a microphone attached, and it's less work to put together than it sounds, because Chirp installs itself and there's nothing to solder. If you've copied files to a USB stick before, you can do this.",
  body=f"""
<h2 id="how">How the pieces fit</h2>
<p>The <b>station</b> stays outside and records when something makes a sound, then sends the recording to a <b>server</b>. The server works out which bird it was, and you see it in the <b>app</b> or a browser.</p>
{FLOW}
<p>The station is the part you have to build. I can host the server for you at ourchirp.com for free, or you can <a href="/learn/self-hosted-birdnet">run it at home</a>.</p>

<h2 id="parts">What you need</h2>
<table class="stack">
<tr><th>Part</th><th>Why</th></tr>
<tr><td>Raspberry Pi 5, 4 GB</td><td>This is the computer. A Pi 4 works too, but it takes longer over each sound.</td></tr>
<tr><td>Its own power supply</td><td>Get the official 27 W one, because with a weaker charger the sound can drop out and it's hard to work out why.</td></tr>
<tr><td>microSD card, 32 GB or more</td><td>Buy a decent brand, since the Pi writes to it all day.</td></tr>
<tr><td>Microphone</td><td>This is the part worth spending money on. The Clippy microphones have become my favorite, because the signal-to-noise ratio is high and the build quality is excellent. They have a 3.5 mm plug, so you'll also need a small USB audio adapter that supplies plug-in power. If you'd rather have something that plugs straight in, the ReSpeaker USB mic array works well.</td></tr>
<tr><td>A dry spot with Wi-Fi</td><td>Ours is in an open sunroom. Under an eave works too, or in a weatherproof box with a hole for the mic.</td></tr>
</table>
<h3>What you can skip</h3>
<p>I'd leave these until later, since the station works fine without them.</p>
<ul>
<li>A <b>Google Coral</b>, which makes the identifying faster. The Pi keeps up fine without it.</li>
<li>An <b>ultrasonic microphone</b>, if you'd like to try bats, since ordinary mics can't hear them.</li>
<li>A <b>second microphone</b> for the other side of the house.</li>
</ul>
<p>If you already have an outdoor camera with a microphone, you may be able to skip the Pi altogether and <a href="/setup.html#cameras">use the camera as a station</a>.</p>

<h2 id="routes">Getting it running</h2>
<table class="stack">
<tr><th>You have</th><th>What happens</th><th>How hard</th></tr>
<tr><td>A new Pi and a blank card</td><td>Chirp makes you two files with your Wi-Fi details in them. You copy those to the card, plug the Pi in and wait.</td><td>Easy if you've copied files to a USB stick before</td></tr>
<tr><td>A Pi that's already running</td><td>You pick the Pi from a list and type its password once. This needs either a Chirp server at home or another station already running on the same network.</td><td>Easy</td></tr>
<tr><td>A Pi and a terminal</td><td>You paste in one line. It works with my server or yours.</td><td>Fine if you've used a command line before</td></tr>
</table>
<p>In Chirp, go to <b>Devices</b>, then <b>Add a station</b>, and it'll walk you through whichever of these you pick. The install takes 10 to 20 minutes, and you can go do something else in the meantime. After that it can keep itself up to date if you'd like.</p>
{img("15-devices", "Adding a station in Chirp: a new Pi, a Pi on this network, Bluetooth or a command", "Add a station, in Chirp.")}

<h2 id="where">Where to put it</h2>
<p>We have two stations. One is in our open porch (it's more of a sunroom), and the other is mounted out in the yard. We get plenty of rain, snow and high winds here, and the one in the sunroom does fine because it's protected.</p>
<p>Outside is much better than behind a closed window, which takes away most of the quieter birds. If you don't have a porch, look for a spot under an eave, and try to stay away from air conditioners, dryer vents and the road, because they rumble in the same low range as owls and doves. Being close to shrubs or trees also helps.</p>
<p>Leave it in one place for about a week, and if it isn't hearing much, move it and compare the two weeks.</p>

<h2 id="mistakes">Settings to check</h2>
<p>Set your location first. Chirp uses it to decide which birds are likely, and without it you'll get birds that don't live anywhere near you. It's also tempting to turn the microphone up, and that does help with quiet birds, but anything close by will start to distort.</p>
<p>And don't believe every name on the first day, because BirdNET does make mistakes. <a href="/learn/identify-birds-by-sound#scores">Here's how to read the scores</a>.</p>
""",
  cta=("Request a free hosted site", "/about#request", "Read the full setup guide", "/setup.html")),

 dict(slug="identify-birds-by-sound", date="2026-12-31",
  title="How to identify birds by sound, with an app or a station", head="Identifying birds by sound",
  card="How phone apps and listening stations compare, and what BirdNET's scores mean.",
  desc="Identify birds by their sound: how BirdNET works, when to use a phone app, when to leave a microphone outside, and how to tell a good identification from a bad one.",
  image="17-recording-top",
  lede="I started listening for bird calls as a scout, walking around in the woods. There's good software for it now, and this page covers how phone apps and listening stations compare and how much to trust what they tell you.",
  body=f"""
<h2 id="two-ways">Phone vs Listening Device</h2>
<p>If a bird is singing right now and you want to know what it is, use your phone. Merlin is very good at this. I also made <a href="/apps#chirp-live">Chirp Live</a>, a free iPhone app that works without a signal and keeps the recording so you can listen to it again.</p>
<p>A phone only listens while you have the app open, though, and I wanted something that listens all the time. A listening device stays outside and records whatever comes by, so you also get the birds that were there overnight or while you were out. And since it's the same yard every day, after a few months you can see what's normal for it.</p>
<table class="stack">
<tr><th></th><th>Phone app</th><th>Listening station</th></tr>
<tr><td>Good for</td><td>A bird you're hearing right now</td><td>The birds that come to one place over time</td></tr>
<tr><td>Listens</td><td>While the app is open</td><td>All the time</td></tr>
<tr><td>What you get</td><td>A name, and a recording in some apps</td><td>The recordings with their times, and a list that builds up</td></tr>
<tr><td>What it takes</td><td>A phone</td><td>A <a href="/learn/backyard-bird-listening-station">Raspberry Pi and a mic</a>, or a camera you already have</td></tr>
</table>

<h2 id="birdnet">What's doing the listening</h2>
<p>Most of these tools, Chirp included, use <b>BirdNET</b>, a model from the Cornell Lab of Ornithology and Chemnitz University of Technology. It takes three seconds of sound at a time, turns that into a picture (a spectrogram), and scores how closely it matches each of the thousands of birds it was trained on.</p>
<p>BirdNET deserves the credit for the naming. Chirp records the sound, checks whether that bird is likely for your area and the time of year, and keeps the recording so you can go back to it. The server uses BirdNET v3 unless you pick a different model.</p>

<h2 id="scores">What the score means</h2>
<p>The score is how confident the model is, so a 90% doesn't mean it's right nine times out of ten. It makes more sense when you also think about how common the bird is. If it's one you hear all the time, a low score usually just means it was far away. If it's something rare, a low score is usually wrong, and even a high one is worth playing back next to a known recording of that species.</p>
<p>If the same rare bird turns up three mornings in a row, that tells you more than one very high score does.</p>
{img("17-recording-top", "A Chirp recording page with an American Goldfinch at 88% and five other species", "Thirty-five seconds in November with six kinds of bird in it. The goldfinch scored 88%.")}

<h2 id="fools">What fools it</h2>
<p>The best mistake we've had was my daughter crying in the middle of the night, which Chirp identified as an Eastern Screech-Owl. (They don't hoot like other owls. It's more of a whinny, or a long trill, so I can sort of see it.)</p>
<p>Birds fool it too. Blue Jays do a convincing Red-shouldered Hawk, and mockingbirds copy all kinds of other birds, so if a name surprises you, play the recording before you believe it.</p>
<p>Chirp is stricter with owls than with other birds because of this. It checks for a hoot at the right pitch, and it wants a much higher score during the day.</p>

<h2 id="learn">Learning them yourself</h2>
<p>Start with the five birds you hear most, which you'll find on your Life List, and play a few recordings of each until you know them. After that it's a lot easier to notice when something else is calling.</p>
<p>Looking at the <a href="/learn/bird-spectrograms">spectrogram</a> while you listen helps too.</p>
""",
  cta=("Get Chirp Live, free", "https://apps.apple.com/us/app/chirp-live-bird-sound-id/id6827668744", "Look around the demo", "/demo")),

 dict(slug="bird-spectrograms", date="2026-12-31",
  title="How to read a bird spectrogram", head="Reading a spectrogram",
  card="How to read the picture that comes with each recording, with examples from our yard.",
  desc="What a spectrogram shows and how to read one: pitch, time and loudness, what common bird sounds look like, and how to spot noise. With pictures from a backyard station.",
  image="12-spectrogram",
  lede="I studied hearing for my PhD (a mix of biophysics, dynamical systems and neuroscience), so this page goes into a little more detail than the others. A spectrogram shows you a sound as a picture, and Chirp makes one for every recording.",
  body=f"""
<h2 id="basics">How it works</h2>
<p>Time goes from left to right and pitch goes up the side, so low notes are at the bottom, and brighter means louder. If you've read music, it's laid out the same way.</p>
{img("sample-blue-jay", "Spectrogram of a Blue Jay calling, seven seconds long", "Seven seconds of a Blue Jay in our yard. Each stack of lines is one call.", True)}
<p>You can <a href="/about#sample-call">play that one on the front page</a> and follow along as the line moves across.</p>

<h2 id="shapes">What the shapes mean</h2>
<p>These are all from our yard. They're the cleanest recordings I could find of each bird calling by itself, cropped to the call, and the percentage is how confident BirdNET was.</p>
<div class="shapes">
<div class="shape">{spec("chickadee", "Two thin level lines, the second lower than the first")}
<div><h3>A thin line, level or bending</h3><p>This is a clear whistle. The chickadee's “fee-bee” is two of them, with the second one lower. A Northern Cardinal whistles too, but its notes bend a lot more.</p><p class="who">Pictured: Black-capped Chickadee, 96%</p></div></div>
<div class="shape">{spec("jay", "Four calls, each a tall stack of evenly spaced lines")}
<div><h3>A stack of lines, one above another</h3><p>Nasal and harsh calls look like this. The Blue Jay is the obvious one, and the White-breasted Nuthatch does it too.</p><p class="who">Pictured: Blue Jay, 97%</p></div></div>
<div class="shape">{spec("chipping", "A row of twelve slanted strokes, evenly spaced")}
<div><h3>A picket fence</h3><p>A trill, where each stroke is one note. Chipping Sparrows and Dark-eyed Juncos both do this and they're easy to mix up. A woodpecker's rattle looks similar.</p><p class="who">Pictured: Chipping Sparrow, 96%</p></div></div>
<div class="shape">{spec("junco", "Six thin vertical strokes with gaps between them")}
<div><h3>A tall, thin stroke</h3><p>These are short chips, which a lot of sparrows and warblers make. Raindrops look about the same, so it helps to listen.</p><p class="who">Pictured: Dark-eyed Junco, 95%</p></div></div>
<div class="shape">{spec("hoot", "Four short bars near the bottom of the picture")}
<div><h3>Short bars down at the bottom</h3><p>Hoots are low and stay at about the same pitch, so they show up as short bars near the bottom. Doves look a lot like this too.</p><p class="who">Pictured: Great Horned Owl, 94%</p></div></div>
</div>
<p>Each line in the stack is a harmonic, and together they make up one note.</p>

<h2 id="texture">Texture</h2>
<p>The thing I think people miss most often is texture. They do see it, but they don't usually describe it. Compare the chickadee and the Blue Jay above. The chickadee is a thin line with nothing around it and it sounds clean, and the jay is filled in from top to bottom with fuzzy edges and it sounds harsh. If you put a word to that when you look at one (clean, buzzy, scratchy, whatever makes sense to you), it's easier to tell apart two birds that call at about the same pitch.</p>

<h2 id="low">Owls and the low-pitch view</h2>
<p>Most songbirds sing somewhere between 2,000 and 8,000 Hz and a Great Horned Owl hoots at about 300, so on a normal spectrogram the owl gets squashed into the bottom edge. If you tap <b>Low pitch</b> on a recording, Chirp stretches that part out so you can see each hoot.</p>
<p>Here are two from our yard with just the low part showing:</p>
{OWLS}

<h2 id="noise">Noise</h2>
<p>Wind is a cloud along the bottom that fades as it goes up, and traffic is a steadier haze below about 1,000 Hz. Rain is thin vertical strokes all over the place, and insects make a flat, bright band that can last the whole recording. Machines make straight, level lines that don't waver, which birds hardly ever do. If all you can see is haze, be skeptical of the name.</p>

<h2 id="colors">The colors in Chirp</h2>
<p>When there's more than one bird in a recording, Chirp gives each one a color and tints the seconds where it was heard. Tap a bird in the list and you'll hear only that part.</p>
{img("12-spectrogram", "A recording in Chirp with six species marked in different colors", "Six species in 35 seconds. Each color is a bird in the list underneath.")}
""",
  cta=("Open a recording in the demo", "/demo", "See what else Chirp does", "/features.html")),

 dict(slug="owls-and-night-migration", date="2026-12-31",
  title="Listening for owls and night migrants from your yard", head="Owls and night flyers",
  card="Recording owls and migrating birds after dark, and why a lot of the flight calls don't get a name.",
  desc="How to record owls and migrating birds at night from your yard: microphone placement, settings for faint hoots, and what nocturnal flight calls can and can't tell you.",
  image="9-night-flight",
  lede="I love the Barred Owl calls. They're eerie, they sound like a primate, and a microphone that's on all night will pick them up whether or not you're awake for it.",
  body=f"""
<h2 id="owls">Owls</h2>
<p>In eastern North America there are three you're most likely to hear. The <b>Great Horned Owl</b> has a deep, even hoot, and in the middle of winter a pair will often answer each other. The <b>Barred Owl</b> call is usually written as “who cooks for you”. The <b>Eastern Screech-Owl</b> mostly whinnies or makes a long, soft trill, so don't go by the name.</p>
<p>Here's what the first two look like:</p>
{OWLS}
<p>This is the Barred Owl page from our yard, which was up to 478 detections when I took the screenshot.</p>
{img("23-barred-owl", "The Barred Owl profile in Chirp with 478 detections", "The Barred Owl page in Chirp.")}
<h3>Microphone and settings</h3>
<p>Put the microphone outside, because hoots carry a long way but they don't get through a double-glazed window very well. Keep it away from anything that hums, too, since a heat pump is at about the same pitch as a Great Horned Owl and it'll cover up a distant one.</p>
<p>Some other recorders filter out everything below a few hundred Hz to cut down on rumble, and that can take the hoots with it. Chirp's stations don't, but it's worth checking if you're using something else.</p>
<p>Scores are lower at night, because the owls are often a long way off, and 20 or 30% isn't unusual. Chirp uses lower thresholds for night birds to allow for that, and then it checks for a hoot at the right pitch so that barking dogs don't get counted.</p>
<p>If you think it's missing one, look under <b>Settings → Detection → Night-Caller Near Misses</b>, which lists the owls that just missed the cutoff and lets you play each one.</p>

<h2 id="migration">Birds flying over</h2>
<p>Most songbirds migrate at night and a lot of them call to each other on the way, so on a good night in May or September there can be thousands going over a town. The calls are tiny, often a single high note that lasts a tenth of a second or less. For a long time the only way to study them was to record all night and go through it by hand.</p>
<p>Chirp uses <b>Nighthawk</b>, a model that Benjamin Van Doren and colleagues built for these calls. It sorts them into 82 species and groups, and since it was trained mostly on birds from eastern North America, that's where it should do best.</p>
<h3>What to expect</h3>
<p>Here's one night in our yard, November 10. Nighthawk found 61 calls, and only three of them could be named to species. Another 17 went to a group of birds that sound alike, 24 to a family such as sparrows or warblers, and the last 17 couldn't be narrowed down at all.</p>
{img("9-night-flight", "Night Flight Calls in Chirp for November 10, with 61 calls", "One November night, late in the season.")}
<p>That's about normal, because experts can't tell a lot of these calls apart either.</p>
<h3>Before you turn it on</h3>
<ul>
<li>It's off by default. You'll find it in <b>Settings → Experimental</b>.</li>
<li>Each station uploads roughly 60–90 MB per hour overnight. That audio is deleted once it's been checked.</li>
<li>It counts calls, so one sparrow calling five times is five.</li>
<li>It does better with an open sky and a mic that points up.</li>
</ul>

<h2 id="bats">Bats</h2>
<p>Bats call well above anything you can hear, and above what an ordinary microphone can record, so you'd need an ultrasonic one that samples at 192 kHz or more. Chirp slows the calls down so you can listen to them, and it'll guess at the species. Some of those guesses are wrong even when the score is high, so I still label that part experimental.</p>
""",
  cta=("Build a station", "/learn/backyard-bird-listening-station", "Look at Night Calls in the demo", "/demo")),

 dict(slug="self-hosted-birdnet", date="2026-12-31",
  title="Self-hosted BirdNET: run your own bird monitoring server", head="Running Chirp at home",
  card="What you need to run the server with Docker, and when BirdNET-Pi or BirdNET-Go might suit you better.",
  desc="Run BirdNET on your own server with Docker: what you need, the command, backups and remote access, and how Chirp, BirdNET-Pi and BirdNET-Go differ.",
  image="feat-grafana",
  lede="We run Chirp on a server at our house, and you can do the same if you have something that runs Docker. There's no subscription, and the recordings stay on your computer unless you share them.",
  body=f"""
<h2 id="what">What you'd be running</h2>
<p>It's one container that takes in the recordings, runs BirdNET on them and serves the website and the apps. Everything is in one folder, so if you want to back it up or move it, that's the folder to copy.</p>
<table class="stack">
<tr><th>Image</th><th>What's in it</th></tr>
<tr><td><code>joshsalvi/chirp</code></td><td>Just the server. I'd start with this one.</td></tr>
<tr><td><code>joshsalvi/chirp-aio</code></td><td>The same, plus the bridge that turns home cameras into stations.</td></tr>
<tr><td><code>joshsalvi/chirp-aio-full</code></td><td>All of that, plus Grafana, Prometheus and remote access.</td></tr>
</table>
<p>All three are free for personal use, and they're in Unraid's Community Apps.</p>

<h2 id="need">What it needs</h2>
<ul>
<li>An Intel or AMD computer that stays on, such as a NAS or an old laptop.</li>
<li>Docker.</li>
<li>Disk space for recordings. Chirp can compress them without losing anything, and delete old sound after a while and still keep the birds on your list.</li>
</ul>
<p>You don't need a graphics card, since BirdNET runs fine on the processor.</p>

<h2 id="run">Starting it</h2>
<p>On Linux:</p>
<pre><code>docker run -d --name chirp \\
  --restart unless-stopped \\
  --network host \\
  -e CHIRP_SECRET_KEY="$(openssl rand -hex 32)" \\
  -e CHIRP_GLOBAL_ADMIN_USERNAME=yourname \\
  -e CHIRP_AUTH_ENABLED=true \\
  -e TZ=America/New_York \\
  -e CHIRP_PORT=8768 \\
  -v /opt/chirp-data:/app/data \\
  joshsalvi/chirp:latest</code></pre>
<p>Open <code>http://that-computer:8768</code> and make an account. <a href="/setup.html#server">The setup guide</a> has the commands for macOS, Windows and Unraid, and what to do next.</p>
<p>Then add a station. If your Raspberry Pi is on the same network, the server can find it and install everything for you.</p>

<h2 id="care">Looking after it</h2>
<ul>
<li>To update, pull the new image and start it again. Your stations get their updates from the server, automatically if you'd like, and go back to the old version if the new one doesn't start.</li>
<li>The database is backed up every day. The recordings aren't, so I'd include that folder in whatever you use to back up everything else.</li>
<li>If you want to reach it from outside the house, Tailscale is built in. I'd use that over opening a port on your router.</li>
</ul>

<h2 id="connect">Connecting it to the rest of the house</h2>
<p>With MQTT and Home Assistant discovery, Chirp shows up in Home Assistant with the last bird, its score and how many species you've had today, and you can build automations on top of that. There's also a Prometheus endpoint and a Grafana dashboard if you like charts, and an overlay for OBS if you stream your feeder.</p>
{img("feat-grafana", "Chirp's Grafana dashboard", "The dashboard that comes with the Grafana image.")}

<h2 id="others">BirdNET-Pi and BirdNET-Go</h2>
<p>These two are also free, use BirdNET and run at home. I make Chirp, so I'm not neutral, but they're both good.</p>
<p><b>BirdNET-Pi</b> puts everything on one Raspberry Pi, including the website, and a lot of people use it and write about it. For one yard and one Pi it's a very good choice. <b>BirdNET-Go</b> is a single, fast program that runs on almost anything, and it has a lot of automation built in if you like wiring things up yourself.</p>
<p>Chirp keeps the listening separate from the server, which makes more sense if you have more than one station or want to use your cameras. I've also put a lot of work into the apps, because I wanted the rest of my family to be able to use it.</p>
<p>You can use them together, since Chirp can bring in clips from a BirdNET-Go station. There's a more detailed <a href="/compare.html">comparison here</a>.</p>
""",
  cta=("Server setup guide", "/setup.html#server", "Code on GitHub", "https://github.com/joshsalvi/chirp")),

 dict(slug="backyard-bird-records", date="2026-12-31",
  title="Keeping a record of the birds in your backyard", head="Keeping track of your yard",
  card="What the counts mean, and how to send your records to eBird and iNaturalist.",
  desc="Track backyard birds over time: life lists, first arrivals, daily and seasonal patterns, diversity scores, and how to send your records to eBird and iNaturalist.",
  image="22-stats-hours",
  lede="I wanted a life list for our yard that I could look back on over the years. Two of my favorites on it so far are the Scarlet Tanagers, which come up from South America for the summer, and the hummingbirds, which are tiny and still get picked up by the microphone.",
  body=f"""
<h2 id="what">What you end up with</h2>
<p>If you leave a station running, you'll build up a list of every species it's heard, with when each one tends to show up during the day and over the year. Our tanagers were first heard on May 21 and last heard on August 29 this year, and I didn't have to write any of that down.</p>
<p>It keeps the recordings too, and that matters because the names come from a computer. If something looks strange you can go back and listen to it, or have a newer model go over it again.</p>
{img("22-stats-hours", "Charts of recordings by month and by hour of day in Chirp", "Our yard, from the demo. It gets going before dawn and is quiet by about six in the evening.")}

<h2 id="read">Making sense of the numbers</h2>
<p>The numbers in Chirp are counts of calls. One Carolina Wren can sing all morning and end up with more detections than a whole flock of geese, so 1,200 detections doesn't mean 1,200 birds.</p>
<p>These are more useful:</p>
<ul>
<li><b>Days heard.</b> A bird that turns up on 25 days in a month is probably living there.</li>
<li><b>First and last dates.</b> You can compare arrivals and departures from one year to the next.</li>
<li><b>Species in a month</b>, compared with the same month the year before.</li>
</ul>
<p>Moving the microphone or changing a setting will shift the numbers too, so it's worth making a note when you do.</p>

<h2 id="diversity">About the diversity scores</h2>
<p>Chirp shows two of them, Shannon and Simpson. The first goes up when there are more species and when they're heard more evenly, and the second is the chance that two calls picked at random come from different species. Ecologists usually work these out from counts of birds and yours come from counts of calls, so use them to compare your yard with itself over time and don't read much into how it compares with someone else's.</p>
{img("11-diversity", "Yard diversity in Chirp: 71 species, Shannon 2.50, balance 87%", "One month: 71 species.")}

<h2 id="share">Sharing what you've found</h2>
<h3>eBird</h3>
<p>You can export your Life List from Chirp and import it at ebird.org. Please look it over first, and take out anything you haven't listened to yourself. Researchers use those records, so a computer's guess shouldn't go in as a sighting.</p>
<h3>iNaturalist</h3>
<p>You can send a single recording straight from its page in Chirp, with the sound, time and place already filled in, and people there will agree with the name or suggest a better one.</p>
<h3>BirdWeather</h3>
<p>If you turn on sharing, your stations show up on BirdWeather's public map alongside everyone else's. You decide how confident Chirp has to be before it sends something, and whether the audio goes with it.</p>

<h2 id="limits">Using it for research</h2>
<p>Researchers do this too (they call it passive acoustic monitoring), but they also measure how far each microphone can hear, how often the model is wrong and what rain does to the results. One backyard station can't tell you that a species is declining. It's good for noticing things in your yard, and you'll have the recordings to go back to.</p>
""",
  cta=("Look at the demo", "/demo", "Build a station", "/learn/backyard-bird-listening-station")),
]

CSS = """
  .learn main { max-width: 760px; margin: 0 auto; padding: 36px 20px 72px; }
  .learn .crumbs { font-size: 14px; color: var(--ink3); margin: 0 0 18px; }
  .learn .crumbs a { color: var(--ink2); }
  .learn .shapes { display: grid; gap: 14px; margin: 22px 0; }
  .learn .shape { display: grid; grid-template-columns: minmax(0, 300px) 1fr; gap: 20px; align-items: center; padding: 14px; border: 1px solid rgba(245,239,230,.12); border-radius: 18px; }
  .learn .shape h3 { margin: 0 0 6px; font-size: 18px; font-weight: 500; }
  .learn .shape p { margin: 0; }
  .learn .shape .who { margin-top: 6px; font-size: 14px; color: var(--ink3); }
  .learn .spec { display: block; width: 100%; height: auto; border-radius: 10px; }
  @media (max-width: 620px) { .learn .shape { grid-template-columns: 1fr; gap: 12px; } }
  .learn .back { display: inline-flex; gap: 8px; align-items: center; margin: 0 0 14px; padding: 10px 16px; border: 1px solid rgba(245,239,230,.2); border-radius: 999px;
                 font-size: 15px; color: var(--ink); text-decoration: none; }
  .learn .back:hover { background: rgba(245,239,230,.07); }
  .learn h2 { margin-top: 48px; }
  .learn .pic { margin: 24px 0; }
  .learn .pic img { display: block; max-width: min(100%, 330px); margin: 0 auto; border-radius: 22px; border: 1px solid rgba(255,255,255,.09); }
  .learn .pic.wide img { max-width: 100%; border-radius: 14px; }
  .learn figcaption { color: var(--ink3); font-size: 14.5px; margin: 10px auto 0; max-width: 520px; text-align: center; }
  .learn .flow { display: block; width: 100%; height: auto; margin: 18px 0; }
  .learn .next { display: flex; flex-wrap: wrap; gap: 12px; margin: 44px 0 0; padding-top: 26px; border-top: 1px solid var(--line); }
  .learn .more-list { list-style: none; padding: 0; margin: 18px 0 0; display: grid; gap: 12px; }
  .learn .more-list li { margin: 0; }
  .learn .more-list a { display: grid; grid-template-columns: 1fr auto; gap: 4px 18px; align-items: center; padding: 18px 20px; text-decoration: none;
                        background: #13261a; border: 1px solid rgba(245,239,230,.14); border-radius: 18px; transition: border-color .15s, background .15s; }
  .learn .more-list .t { font: 500 19px/1.35 var(--serif); color: var(--ink); }
  .learn .more-list .d { grid-column: 1; font-size: 15.5px; line-height: 1.5; color: var(--ink2); }
  .learn .more-list .go { grid-column: 2; grid-row: 1 / span 2; font-size: 14.5px; color: #fbbf24; white-space: nowrap; }
  .learn .more-list a:hover, .learn .more-list a:focus-visible { background: #1a3323; border-color: rgba(251,191,36,.6); }
  .learn .more-list a:focus-visible { outline: 2px solid #fbbf24; outline-offset: 3px; }
  @media (max-width: 560px) { .learn .more-list a { grid-template-columns: 1fr; } .learn .more-list .go { grid-column: 1; grid-row: auto; margin-top: 6px; } }
"""
FOOT = """<footer><div class="bar"><span>© 2026 Joshua Salvi · Chirp Bird Monitor</span><span class="links"><a href="/about">About</a><a href="/learn">Learn</a><a href="/setup.html">Setup guide</a><a href="/guide.html">User guide</a><a href="/troubleshooting.html">Troubleshooting</a><a href="/support.html">Support</a><a href="https://github.com/joshsalvi/chirp" target="_blank" rel="noopener">GitHub</a><a href="/privacy.html">Privacy</a></span></div></footer>
<script src="/site.js?v=%s" defer></script>""" % VERSION


def page(title, body):
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<link rel="icon" href="/favicon.ico?v={VERSION}" sizes="16x16 32x32 48x48">
<link rel="icon" href="/favicon.svg?v={VERSION}" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png?v={VERSION}">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{title}</title>
<link rel="stylesheet" href="/docs.css?v={VERSION}">
<style>{CSS}</style>
</head>
<body>
<div class="learn">
<main>
{body}
</main>
</div>
{FOOT}
</body>
</html>
"""


def label_cells(body):
    """On a phone each row of a table.stack becomes a block and the header row
    is hidden, so with three columns or more every cell carries its column's
    name (docs.css shows it). With two, a row reads fine without."""
    def table(m):
        heads = [re.sub(r"<[^>]+>", "", h).strip() for h in re.findall(r"<th>(.*?)</th>", m.group(0), re.S)]
        if len(heads) < 3:
            return m.group(0)

        def line(r):
            cells = iter(heads)

            def td(_):
                h = next(cells)
                return f'<td data-th="{html.escape(h, quote=True)}">' if h else "<td>"
            return re.sub(r"<td>", td, r.group(0))
        return re.sub(r"<tr><td>.*?</tr>", line, m.group(0), flags=re.S)
    return re.sub(r'<table class="stack">.*?</table>', table, body, flags=re.S)


for _a in ARTICLES:
    _a["body"] = label_cells(_a["body"])


def for_the_app():
    """The guides for components/Learn.jsx. The pictures are bundled, so they
    also show on a server at home and in the iPhone app."""
    root = Path(__file__).resolve().parents[1]
    pics, guides = set(), []

    def pic(m):
        pics.add(m.group(1))
        return f'data-pic="{m.group(1)}"'
    for a in ARTICLES:
        body = re.sub(r'src="/about-img/([\w-]+)\.webp\?v=[^"]*"', pic, a["body"].strip())
        body = re.sub(r'href="/(?!learn/)', 'href="https://ourchirp.com/', body)
        guides.append({"slug": a["slug"], "title": a["head"], "lede": a["lede"], "body": body})
    for fork in ("chirp-server", "chirp-server-instances"):
        src = root / fork / "frontend" / "src"
        (src / "lib" / "learnGuides.json").write_text(json.dumps(guides, ensure_ascii=False, indent=1) + "\n")
        out = src / "assets" / "learn"
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        for name in sorted(pics):
            shutil.copyfile(root / "chirp-server-instances/frontend/public/about-img" / f"{name}.webp", out / f"{name}.webp")
    print(f"ok learn in the app: {len(guides)} guides, {len(pics)} pictures")


def minutes(a):
    return max(1, round(len(re.sub(r"<[^>]+>", " ", a["body"]).split()) / 220))


def row(a):
    """The whole card is the link."""
    return (f'<li><a href="/learn/{a["slug"]}"><span class="t">{a["head"]}</span><span class="d">{a["card"]}</span>'
            f'<span class="go">{minutes(a)} min read →</span></a></li>')


def main(public):
    out = Path(public)
    (out / "learn").mkdir(exist_ok=True)
    for a in ARTICLES:
        c = a["cta"]
        ext = lambda u: ' target="_blank" rel="noopener"' if u.startswith("https://") else ""
        others = "\n".join(row(x) for x in ARTICLES if x is not a)
        body = f"""<a class="back" href="/learn"><span aria-hidden="true">←</span> All guides</a>
<article>
<h1>{a["head"]}</h1>
<p class="lede">{a["lede"]}</p>
{a["body"].strip()}
<div class="next"><a class="btn btn-primary" href="{c[1]}"{ext(c[1])}>{c[0]}</a><a class="btn btn-ghost" href="{c[3]}"{ext(c[3])}>{c[2]}</a></div>
</article>
<h2>More to read</h2>
<ul class="more-list">
{others}
</ul>"""
        (out / "learn" / f'{a["slug"]}.html').write_text(page(a["title"], body))
    hub = f"""<p class="crumbs"><a href="/about">Chirp</a></p>
<h1>Learn about birds by ear</h1>
<p class="lede">I've had a microphone running at our house since May, and these pages are what I've learned from it so far. My PhD was a mix of biophysics, dynamical systems and neuroscience, and it was about hearing, so there may be more in here about sound than you were expecting.</p>
<ul class="more-list">
{chr(10).join(row(a) for a in ARTICLES)}
</ul>
<h2>Looking for instructions?</h2>
<p>The <a href="/setup.html">setup guide</a> has the step-by-step for stations, cameras and servers, the <a href="/guide.html">user guide</a> goes through the app, and there's a <a href="/troubleshooting.html">troubleshooting page</a> for when something isn't working. You can also just <a href="/demo">poke around the demo</a>.</p>"""
    (out / "learn.html").write_text(page("Learn", hub))
    # Titles and descriptions for seo-pages.py, so they're written once.
    print("ok learn pages:", len(ARTICLES))
    for_the_app()


META = {f'learn/{a["slug"]}.html': {k: a[k] for k in ("slug", "title", "desc", "image", "date")} for a in ARTICLES}

if __name__ == "__main__":
    main(sys.argv[1])
