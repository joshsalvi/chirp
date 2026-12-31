#!/usr/bin/env python3
"""The Learn pages at ourchirp.com/learn (ourchirp.com only).

    python scripts/learn-pages.py chirp-server-instances/frontend/public

Writes learn.html and learn/*.html. Run it before site-nav.py and
seo-pages.py, which add the menu, titles and structured data. The pages live
one folder down, so every address here starts with a slash.
"""
import re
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
  card="What I'd buy, where I'd put it, and how to get it going without soldering anything.",
  desc="How to build a backyard bird listening station: the parts you need and the ones you don't, where to put the microphone, and how to set up the Raspberry Pi.",
  image="15-devices",
  lede="A station is a small computer with a microphone attached, sitting somewhere dry and listening to your yard. If you're comfortable setting up a new phone, I think you'll be fine.",
  body=f"""
<h2 id="how">How the pieces fit</h2>
<p>The <b>station</b> sits in the yard and records whenever something makes a sound. It sends that to a <b>server</b>, which works out which bird it was and holds on to the recording, and then you look through it all in the <b>app</b> or a browser.</p>
{FLOW}
<p>The station is the only piece you have to build. I'm happy to host the server side for you at ourchirp.com (it's free), or you can <a href="/learn/self-hosted-birdnet">run it at home</a> if you'd rather.</p>

<h2 id="parts">What you need</h2>
<table class="stack">
<tr><th>Part</th><th>Why</th></tr>
<tr><td>Raspberry Pi 5, 4 GB</td><td>This is the computer. A Pi 4 also works, it just takes longer over each sound.</td></tr>
<tr><td>Its own power supply</td><td>Get the official 27 W one. A weaker charger makes the sound drop out now and then, and it can take ages to work out why.</td></tr>
<tr><td>microSD card, 32 GB or more</td><td>Buy a decent brand, since the Pi writes to it all day.</td></tr>
<tr><td>USB microphone</td><td>This matters more than anything else on the list. Chirp has been tested most with the ReSpeaker USB mic array.</td></tr>
<tr><td>A dry spot with Wi-Fi</td><td>Under an eave, say, or in a weatherproof box with a hole for the mic.</td></tr>
</table>
<h3>What you can skip</h3>
<p>You don't need any of these to get started, and I'd hold off until you've lived with it for a while.</p>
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
<p>I'd worry about this more than about which microphone to buy. An inexpensive one in a good spot will do better than a nice one sitting behind a window.</p>
<ul>
<li>Put it outside if you possibly can, because a closed window takes away most of the quieter birds.</li>
<li>Tuck it under something. Rain on the box is remarkably loud.</li>
<li>Keep it away from the air conditioner, the dryer vent and the road, which all rumble in the same low range as owls and doves.</li>
<li>Closer to shrubs or trees is better than the middle of a lawn, since that's where the birds are.</li>
</ul>
<p>Give a spot about a week before you decide. Then try another one and compare the two.</p>

<h2 id="mistakes">Easy mistakes</h2>
<ul>
<li>Forgetting to set your location. Chirp uses it to decide which birds are plausible, and without it you'll see some very exotic visitors.</li>
<li>Turning the microphone up too high. It helps with the quiet birds, but the blue jay right next to it turns into noise.</li>
<li>Powering the Pi with whatever phone charger was in the drawer.</li>
<li>Taking every name at face value on the first day. <a href="/learn/identify-birds-by-sound#scores">Here's how to read the scores</a>.</li>
</ul>
""",
  cta=("Request a free hosted site", "/about#request", "Read the full setup guide", "/setup.html")),

 dict(slug="identify-birds-by-sound", date="2026-12-31",
  title="How to identify birds by sound, with an app or a station", head="Figuring out who's singing",
  card="When a phone app is plenty, when it's worth leaving a microphone outside, and how much to believe either one.",
  desc="Identify birds by their sound: how BirdNET works, when to use a phone app, when to leave a microphone outside, and how to tell a good identification from a bad one.",
  image="17-recording-top",
  lede="You'll hear far more birds than you ever see. Software has gotten surprisingly good at telling them apart, and I'd argue the best use of it is getting better at it yourself.",
  body=f"""
<h2 id="two-ways">On your phone, or outside all day</h2>
<p>If something's singing right now and you just want to know what it is, use your phone. Merlin is very good at this. I also made <a href="/apps#chirp-live">Chirp Live</a>, a free iPhone app that does the same job without a signal and keeps the recording so you can listen again later.</p>
<p>The other option is to leave a microphone outside and look at what it heard later on. That gets you the birds that come by at five in the morning, or while you're at work, or in the middle of the night. And because it's the same yard every day, after a few months you start to get a feel for what's normal there and what's unusual.</p>
<table class="stack">
<tr><th></th><th>Phone app</th><th>Listening station</th></tr>
<tr><td>Good for</td><td>This bird, here, now</td><td>Everything that visits one place</td></tr>
<tr><td>Listens</td><td>When you open it</td><td>All day and all night</td></tr>
<tr><td>Afterwards you have</td><td>A name, and maybe a recording</td><td>Every recording, a list that grows, and the time of each visit</td></tr>
<tr><td>What it takes</td><td>A phone</td><td>A <a href="/learn/backyard-bird-listening-station">Raspberry Pi and a mic</a>, or a camera you already have</td></tr>
</table>

<h2 id="birdnet">What's doing the listening</h2>
<p>Most of these tools, Chirp included, use <b>BirdNET</b>, a model from the Cornell Lab of Ornithology and Chemnitz University of Technology. It takes three seconds of sound at a time, turns that into a picture (a spectrogram), and scores how closely it matches each of the thousands of birds it was trained on.</p>
<p>So the naming is BirdNET's work, and it deserves the credit. What Chirp adds is catching the sound in the first place, checking whether that bird makes sense for where you live and the time of year, and keeping the recording so you can go back to it. The server uses BirdNET v3 unless you pick something else.</p>

<h2 id="scores">What the score means</h2>
<p>The score is how confident the model is, which isn't quite the same as how likely it is to be right. A 90% doesn't mean it's correct nine times out of ten. In practice, I'd weigh the score together with how common the bird is:</p>
<ul>
<li><b>A common bird with a high score</b> is almost always right.</li>
<li><b>A common bird with a low score</b> is usually right too, just far away.</li>
<li><b>A rare bird with a low score</b> is usually wrong.</li>
<li><b>A rare bird with a high score</b> deserves a proper listen. Play it next to a known recording of that species and see if you're convinced.</li>
</ul>
<p>And if the same rare bird turns up three mornings in a row, I'd take that over one very high score.</p>
{img("17-recording-top", "A Chirp recording page with an American Goldfinch at 88% and five other species", "Thirty-five seconds in November with six kinds of bird in it. The goldfinch scored 88%.")}

<h2 id="fools">What fools it</h2>
<p>Blue Jays do a convincing Red-shouldered Hawk, and mockingbirds will imitate just about anyone. Dogs, trucks and squeaky gates can all pass for an owl from far enough away. So if a name surprises you, have a listen before you believe it.</p>
<p>That's why Chirp is stricter with owls. It checks that there's a hoot at the right pitch, and it wants a much higher score during the day.</p>

<h2 id="learn">Learning them yourself</h2>
<p>I'd start with the five birds you hear most. Your Life List will tell you who they are, and you can play a few recordings of each while the coffee's brewing. Once those five are familiar, anything else that shows up is much easier to notice.</p>
<p>It also helps to look at the sound while you listen, which is where <a href="/learn/bird-spectrograms">spectrograms</a> come in.</p>
""",
  cta=("Get Chirp Live, free", "https://apps.apple.com/us/app/chirp-live-bird-sound-id/id6827668744", "Look around the demo", "/demo")),

 dict(slug="bird-spectrograms", date="2026-12-31",
  title="How to read a bird spectrogram", head="Reading a spectrogram",
  card="It looks like static until somebody points out what's what, and then you can't unsee it.",
  desc="What a spectrogram shows and how to read one: pitch, time and loudness, what common bird sounds look like, and how to spot noise. With pictures from a backyard station.",
  image="12-spectrogram",
  lede="A spectrogram is a picture of a sound. It's handy for birds because most calls are over before you've had a chance to think about them, and this way you can take your time.",
  body=f"""
<h2 id="basics">How it works</h2>
<p>If you've ever read music, it's the same idea. Time runs from left to right, pitch goes up the side with the low notes at the bottom, and the brighter something is, the louder it was.</p>
{img("sample-blue-jay", "Spectrogram of a Blue Jay calling, seven seconds long", "A Blue Jay in Massachusetts, seven seconds. Each stack of lines is one “jay!”.", True)}
<p>You can <a href="/about#sample-call">play that one on the front page</a> and follow along as the line moves across.</p>

<h2 id="shapes">What the shapes mean</h2>
<p>These are all from my yard. I picked the cleanest recordings I had, with only one bird calling, and cropped them to the call. The percentage is how confident BirdNET was.</p>
<div class="shapes">
<div class="shape">{spec("chickadee", "Two thin level lines, the second lower than the first")}
<div><h3>A thin line, level or bending</h3><p>A clear whistle. Black-capped Chickadee's “fee-bee”, Northern Cardinal.</p><p class="who">Pictured: Black-capped Chickadee, 96%</p></div></div>
<div class="shape">{spec("jay", "Four calls, each a tall stack of evenly spaced lines")}
<div><h3>A stack of lines, one above another</h3><p>A nasal or harsh note. Blue Jay, White-breasted Nuthatch.</p><p class="who">Pictured: Blue Jay, 97%</p></div></div>
<div class="shape">{spec("chipping", "A row of twelve slanted strokes, evenly spaced")}
<div><h3>A picket fence</h3><p>A trill or rattle. Chipping Sparrow, Dark-eyed Junco, woodpeckers.</p><p class="who">Pictured: Chipping Sparrow, 96%</p></div></div>
<div class="shape">{spec("junco", "Six thin vertical strokes with gaps between them")}
<div><h3>A tall, thin stroke</h3><p>A click or a chip. Many sparrows and warblers, and raindrops.</p><p class="who">Pictured: Dark-eyed Junco, 95%</p></div></div>
<div class="shape">{spec("hoot", "Four short bars near the bottom of the picture")}
<div><h3>Short bars down at the bottom</h3><p>A hoot. Owls and doves.</p><p class="who">Pictured: Great Horned Owl, 94%</p></div></div>
</div>
<p>The stack of lines is called harmonics. It's the same reason a violin and a flute sound different on the same note.</p>

<h2 id="low">Why owls are easy to miss</h2>
<p>Most songbirds sing somewhere between 2,000 and 8,000 Hz, while a Great Horned Owl hoots at only a few hundred. On a normal spectrogram that ends up as a smudge along the bottom edge, which is easy to overlook. If you tap <b>Low pitch</b> on a recording in Chirp, it stretches out that bottom part so you can see the individual hoots.</p>
<p>Here are two from my yard with only the low part showing:</p>
{OWLS}

<h2 id="noise">What isn't a bird</h2>
<p>Wind looks like a cloud along the bottom that fades as it goes up, and traffic is a steadier haze below about 1,000 Hz. Rain shows up as thin vertical strokes scattered everywhere. Insects tend to make a flat, bright band that goes on and on.</p>
<p>Machines draw perfectly straight, level lines, and birds almost never do, so that one's a good giveaway. If you're not sure about a name and all you can see is haze, I'd be skeptical.</p>

<h2 id="colors">The colors in Chirp</h2>
<p>When there's more than one bird in a recording, Chirp gives each one a color and tints the seconds where it was heard. Tap a bird in the list and you'll hear only that part, which I find is the quickest way to learn which sound belongs to whom.</p>
{img("12-spectrogram", "A recording in Chirp with six species marked in different colors", "Six species in 35 seconds. Each color is a bird in the list underneath.")}
""",
  cta=("Open a recording in the demo", "/demo", "See what else Chirp does", "/features.html")),

 dict(slug="owls-and-night-migration", date="2026-12-31",
  title="Listening for owls and night migrants from your yard", head="Owls, and the birds that fly over at night",
  card="How to catch them on a recording, and why so many of the flight calls never get a name.",
  desc="How to record owls and migrating birds at night from your yard: microphone placement, settings for faint hoots, and what nocturnal flight calls can and can't tell you.",
  image="9-night-flight",
  lede="If you've got trees nearby, there's a decent chance you've got an owl. Leaving a microphone out for a week or two is a pretty good way to find out.",
  body=f"""
<h2 id="owls">Owls</h2>
<p>Here in the east there are three you're likely to hear. The <b>Great Horned Owl</b> has a deep, even hoot, and in the middle of winter you'll often get a pair answering each other. The <b>Barred Owl</b> is the one that sounds like “who cooks for you?”. The <b>Eastern Screech-Owl</b> is badly named, since what you'll hear is a whinny or a long, soft trill.</p>
<p>Here's what the first two look like:</p>
{OWLS}
<p>The yard in the demo is mine, in Massachusetts, and by the end of December it had picked up a Barred Owl 478 times.</p>
{img("23-barred-owl", "The Barred Owl profile in Chirp with 478 detections", "478 Barred Owl detections in one yard.")}
<h3>Giving yourself a good chance</h3>
<p>The microphone needs to be outside, because hoots carry a long way but not through a double-glazed window. It also helps to keep it away from anything that hums. A heat pump sits at about the same pitch as a Great Horned Owl, and the heat pump will win.</p>
<p>If you're using some other recorder, check that it isn't cutting off the low end. Some of them drop everything below a few hundred Hz to get rid of rumble, and the hoots can go with it (Chirp's stations don't do this).</p>
<p>I'd also expect lower scores at night. A distant owl might only get 20 or 30%, so Chirp uses separate, lower thresholds for night birds, and then checks for a hoot at the right pitch so that a dog three houses down doesn't count.</p>
<p>If you think it's missing one, have a look under <b>Settings → Detection → Night-Caller Near Misses</b>. That's a list of the owls that almost made the cut, and you can play each of them.</p>

<h2 id="migration">Birds flying over</h2>
<p>Most songbirds migrate at night, and many of them call to each other as they go. On a good night in May or September there can be thousands going over a town. The calls themselves are tiny, usually a single high note that lasts a tenth of a second or less, and for a long time the only way to study them was to record all night and go through it by hand.</p>
<p>Chirp uses <b>Nighthawk</b>, a model that Benjamin Van Doren and colleagues built for exactly this. It can sort calls into 82 species and groups. It was trained mostly on birds from eastern North America, so that's where I'd trust it most.</p>
<h3>What to expect</h3>
<p>Here's one night in my yard, November 10. Nighthawk found 61 calls, and only three of them could be named to species. Another 17 went to a group of birds that sound alike, 24 to a family such as sparrows or warblers, and the last 17 couldn't be narrowed down at all.</p>
{img("9-night-flight", "Night Flight Calls in Chirp for November 10, with 61 calls", "One November night, late in the season.")}
<p>That's about what you should expect. Plenty of flight calls can't be told apart by experts either, and I'd be suspicious of anything that put a name on every one.</p>
<h3>Before you turn it on</h3>
<ul>
<li>It's off by default. You'll find it in <b>Settings → Experimental</b>.</li>
<li>Each station uploads roughly 60–90 MB per hour overnight. That audio is deleted once it's been checked.</li>
<li>It's counting calls and not birds, so one chatty sparrow might be five of them.</li>
<li>It does better with an open sky and a mic that points up.</li>
</ul>

<h2 id="bats">And bats</h2>
<p>Bats call well above anything you can hear, and above what an ordinary microphone can record, so you'd need an ultrasonic one that samples at 192 kHz or more. Chirp slows the calls down so you can listen to them, and it'll take a guess at the species. I still label that part experimental, because some of the guesses are confidently wrong.</p>
""",
  cta=("Build a station", "/learn/backyard-bird-listening-station", "Look at Night Calls in the demo", "/demo")),

 dict(slug="self-hosted-birdnet", date="2026-12-31",
  title="Self-hosted BirdNET: run your own bird monitoring server", head="Running the whole thing at home",
  card="If you've already got a server or an old laptop running Docker, here's what's involved (and when I'd use something else).",
  desc="Run BirdNET on your own server with Docker: what you need, the command, backups and remote access, and how Chirp, BirdNET-Pi and BirdNET-Go differ.",
  image="feat-grafana",
  lede="If you already have something at home that runs Docker, you can keep all of this on your hardware. There's no subscription, and your recordings stay in the house unless you decide to share them.",
  body=f"""
<h2 id="what">What you'd be running</h2>
<p>It's a single container. It takes in recordings from your stations and cameras, runs BirdNET on them, and serves the website and the apps. Everything lives in one folder, so it's easy to back up or move.</p>
<table class="stack">
<tr><th>Image</th><th>What's in it</th></tr>
<tr><td><code>joshsalvi/chirp</code></td><td>Just the server. I'd start with this one.</td></tr>
<tr><td><code>joshsalvi/chirp-aio</code></td><td>The same, plus the bridge that turns home cameras into stations.</td></tr>
<tr><td><code>joshsalvi/chirp-aio-full</code></td><td>All of that, plus Grafana, Prometheus and remote access.</td></tr>
</table>
<p>All three are free for personal use, and they're in Unraid's Community Apps.</p>

<h2 id="need">What it needs</h2>
<ul>
<li>An Intel or AMD computer that stays on: a NAS, a mini PC, an old laptop.</li>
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
<p>With MQTT and Home Assistant discovery, Chirp shows up as a device with the last bird, its score and how many species you've had today. From there it's up to you (flashing a light when a cardinal turns up, for instance). There's also a Prometheus endpoint and a Grafana dashboard if you like charts, and an overlay for OBS if you stream your feeder.</p>
{img("feat-grafana", "Chirp's Grafana dashboard", "The dashboard that comes with the Grafana image.")}

<h2 id="others">Chirp, BirdNET-Pi or BirdNET-Go?</h2>
<p>All three are free, use BirdNET and run at home. I make one of them, so take this with a grain of salt.</p>
<ul>
<li><b>BirdNET-Pi</b> puts everything on one Raspberry Pi, including the website. Lots of people use it and there's plenty written about it, so for one yard and one Pi it's a very good choice.</li>
<li><b>BirdNET-Go</b> is a single, fast program that runs on just about anything, with a lot of automation built in. If you like small tools that you can wire up yourself, I'd look there first.</li>
<li><b>Chirp</b> keeps the listening separate from the server. That makes more sense if you have a few stations, want to use cameras, or want to share it with family on their phones and the TV.</li>
</ul>
<p>You can also mix them, since Chirp can bring in clips from a BirdNET-Go station you already have. There's a more detailed <a href="/compare.html">comparison here</a>.</p>
""",
  cta=("Server setup guide", "/setup.html#server", "Code on GitHub", "https://github.com/joshsalvi/chirp")),

 dict(slug="backyard-bird-records", date="2026-12-31",
  title="Keeping a record of the birds in your backyard", head="Keeping track of your yard's birds",
  card="What the numbers can tell you, where they'll mislead you, and how to pass good records on to eBird and iNaturalist.",
  desc="Track backyard birds over time: life lists, first arrivals, daily and seasonal patterns, diversity scores, and how to send your records to eBird and iNaturalist.",
  image="22-stats-hours",
  lede="Putting a name to a song is fun, but I'd argue the interesting part comes later, when you can look back and see who came through and when.",
  body=f"""
<h2 id="what">What you end up with</h2>
<p>If you leave a station running, you'll build up a list of every species it's heard, along with when each one tends to show up (by hour, month and season). You don't have to do anything for that.</p>
<p>You also get the recordings themselves, and I think those matter most. Without them, all you have is a list of things a computer said. With them, you can go back to that odd call from last April, or have a newer model take another pass at it.</p>
{img("22-stats-hours", "Charts of recordings by month and by hour of day in Chirp", "My yard, from the demo. Things get going before dawn and quiet down by about six in the evening.")}

<h2 id="read">Making sense of the numbers</h2>
<p>A microphone counts calls, and one Carolina Wren who won't let it go can easily outnumber a flock of geese. So 1,200 detections doesn't mean 1,200 birds, or even that there were many birds at all.</p>
<p>These are more reliable:</p>
<ul>
<li><b>Days heard.</b> A bird that turns up on 25 days in a month is probably living there.</li>
<li><b>First and last dates.</b> You can compare arrivals and departures from one year to the next.</li>
<li><b>The number of species in a month</b>, compared with that same month last year. (Comparing May with January mostly tells you it's May.)</li>
</ul>
<p>Moving the microphone or changing a setting will shift the numbers too, so it's worth making a note when you do.</p>

<h2 id="diversity">About the diversity scores</h2>
<p>Chirp shows two of them, Shannon and Simpson. The first goes up when there are more species and when they're heard more evenly. The second is the chance that two calls picked at random come from different species. Ecologists use the same formulas, but usually on counts of birds, whereas yours are counts of calls. They're fine for comparing your yard with itself over time, and I wouldn't use them to compare it with anyone else's.</p>
{img("11-diversity", "Yard diversity in Chirp: 71 species, Shannon 2.50, balance 87%", "One month: 71 species.")}

<h2 id="share">Sharing what you've found</h2>
<h3>eBird</h3>
<p>You can export your Life List from Chirp and import it at ebird.org. Please look it over first, and take out anything you haven't listened to yourself. Researchers use those records, so a computer's guess shouldn't go in as a sighting.</p>
<h3>iNaturalist</h3>
<p>You can send a single recording straight from its page in Chirp, with the sound, time and place already filled in. People there will agree with the name or suggest a better one, which is very helpful when you're not sure.</p>
<h3>BirdWeather</h3>
<p>If you turn on sharing, your stations show up on BirdWeather's public map alongside everyone else's. You decide how confident Chirp has to be before it sends something, and whether the audio goes with it.</p>

<h2 id="limits">Does it count as science?</h2>
<p>Sort of. Researchers do leave recorders out in the field (they call it passive acoustic monitoring), but they also work out how far each microphone can hear, how often the model gets it wrong, and what rain does to the results. One backyard station can't tell you that a species is declining, and I'd be careful about reading too much into it. What it does very well is help you notice things, and then you have the recording to show for it.</p>
""",
  cta=("Look at a year in the demo", "/demo", "Build a station", "/learn/backyard-bird-listening-station")),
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
<p class="lede">I've had a microphone running in my yard since the spring, and these are the things I'd want to know if I were starting over.</p>
<ul class="more-list">
{chr(10).join(row(a) for a in ARTICLES)}
</ul>
<h2>Looking for instructions?</h2>
<p>The <a href="/setup.html">setup guide</a> has the step-by-step for stations, cameras and servers, the <a href="/guide.html">user guide</a> goes through the app, and there's a <a href="/troubleshooting.html">troubleshooting page</a> for when something isn't working. You can also just <a href="/demo">poke around the demo</a>.</p>"""
    (out / "learn.html").write_text(page("Learn", hub))
    # Titles and descriptions for seo-pages.py, so they're written once.
    print("ok learn pages:", len(ARTICLES))


META = {f'learn/{a["slug"]}.html': {k: a[k] for k in ("slug", "title", "desc", "image", "date")} for a in ARTICLES}

if __name__ == "__main__":
    main(sys.argv[1])
