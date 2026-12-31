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


FLOW = """<svg class="flow" viewBox="0 0 760 120" role="img" aria-label="The station sends recordings to the server, and the apps show what it heard">
<g fill="none" stroke="#fbbf24" stroke-width="2.5" stroke-dasharray="6 8" stroke-linecap="round"><path d="M206 60H270"/><path d="M490 60H554"/></g>
<g fill="#13261a" stroke="rgba(245,239,230,.16)"><rect x="4" y="16" width="194" height="88" rx="18"/><rect x="282" y="16" width="200" height="88" rx="18"/><rect x="562" y="16" width="194" height="88" rx="18"/></g>
<g font-family="-apple-system, Segoe UI, sans-serif" fill="#f5efe6" text-anchor="middle"><g font-size="18" font-weight="600"><text x="101" y="55">Station</text><text x="382" y="55">Server</text><text x="659" y="55">Apps</text></g>
<g font-size="13.5" fill="#9fb0a2"><text x="101" y="80">a Pi and a microphone</text><text x="382" y="80">ours or yours</text><text x="659" y="80">phone, browser, TV</text></g></g></svg>"""

ARTICLES = [
 dict(slug="backyard-bird-listening-station", date="2026-12-31",
  title="Build a backyard bird listening station with a Raspberry Pi",
  card="What to buy, where to put it, and three ways to get it running. No soldering.",
  desc="How to build a backyard bird listening station: the parts you need and the ones you don't, where to put the microphone, and how to set up the Raspberry Pi.",
  image="15-devices",
  lede="It's a small computer with a microphone, sitting somewhere dry and listening to your yard. If you can set up a new phone, you can probably build one.",
  body=f"""
<h2 id="how">How the pieces fit</h2>
<p>There are three parts. The <b>station</b> sits in the yard and records whenever something makes a sound. The <b>server</b> works out which bird it was and keeps the recording. The <b>apps</b> are how you look at it all.</p>
{FLOW}
<p>You only have to build the first one. We'll run the server for you at ourchirp.com, free, or you can <a href="/learn/self-hosted-birdnet">run it at home</a>.</p>

<h2 id="parts">What you need</h2>
<table class="stack">
<tr><th>Part</th><th>Why</th></tr>
<tr><td>Raspberry Pi 5, 4 GB</td><td>The computer. A Pi 4 works, but it takes longer over each sound.</td></tr>
<tr><td>Its own power supply</td><td>The official 27 W one. With a weak charger the sound drops out, and it's a hard problem to spot.</td></tr>
<tr><td>microSD card, 32 GB or more</td><td>A good brand. It's written to all day.</td></tr>
<tr><td>USB microphone</td><td>This decides how many birds you'll hear. We test with a ReSpeaker USB mic array.</td></tr>
<tr><td>A dry spot with Wi-Fi</td><td>Under an eave, in a shed window, in a weatherproof box with a hole for the mic.</td></tr>
</table>
<h3>What you can skip</h3>
<p>None of these are needed to start. Add them later if you find you want them.</p>
<ul>
<li>A <b>Google Coral</b>, which speeds up the identifying. The Pi keeps up without one.</li>
<li>An <b>ultrasonic microphone</b>, if you'd like bats too. Ordinary mics can't hear them.</li>
<li>A <b>second microphone</b> for the other side of the house.</li>
</ul>
<p>Already have an outdoor camera with a microphone? You may not need any of this. <a href="/setup.html#cameras">Cameras can be stations</a>.</p>

<h2 id="routes">Pick a way to set it up</h2>
<table class="stack">
<tr><th>You have</th><th>What happens</th><th>How hard</th></tr>
<tr><td>A new Pi and a blank card</td><td>Chirp makes two files for the card with your Wi-Fi in them. Copy them over, plug in, and wait.</td><td>Easy, if you've ever copied files to a USB stick</td></tr>
<tr><td>A Pi that's already running</td><td>Pick the Pi from a list and type its password once. You need a Chirp server at home, or a station that's already running on the same network.</td><td>Easy</td></tr>
<tr><td>A Pi and a terminal</td><td>Paste one line. It works with our server or yours.</td><td>Fine if you've used a command line before</td></tr>
</table>
<p>In Chirp, open <b>Devices</b>, choose <b>Add a station</b>, and it walks you through whichever one you pick. Installing takes 10 to 20 minutes and you don't have to watch it. After that the station updates itself if you want it to.</p>
{img("15-devices", "Adding a station in Chirp: a new Pi, a Pi on this network, Bluetooth or a command", "Add a station, in Chirp.")}

<h2 id="where">Where to put it</h2>
<p>This matters more than anything you can buy. A cheap microphone in a good spot beats an expensive one behind glass.</p>
<ul>
<li><b>Outside, not in.</b> A closed window takes away most of the quiet birds.</li>
<li><b>Under something.</b> Rain drumming on a box is the loudest thing in the yard.</li>
<li><b>Away from machines.</b> Air conditioners, pool pumps, dryer vents and the road all sit in the same low range as owls and doves.</li>
<li><b>Near cover.</b> Shrubs, a hedge or the edge of trees, more than the middle of a lawn.</li>
</ul>
<p>Leave it there for a week before you judge it. Then try somewhere else and compare the two weeks.</p>

<h2 id="mistakes">Easy mistakes</h2>
<ul>
<li>Forgetting to set the location. Chirp uses it to work out which birds are possible, and without it you'll get some very exotic visitors.</li>
<li>Turning the microphone up too far. Quiet birds get louder, and the blue jay at the feeder turns into noise.</li>
<li>Using the phone charger from the drawer.</li>
<li>Trusting every name on the first day. <a href="/learn/identify-birds-by-sound#scores">Here's how to read the scores</a>.</li>
</ul>
""",
  cta=("Request a free hosted site", "/about#request", "Read the full setup guide", "/setup.html")),

 dict(slug="identify-birds-by-sound", date="2026-12-31",
  title="How to identify birds by sound, with an app or a station",
  card="What a phone app is good at, what a microphone left outside is good at, and how far to trust either.",
  desc="Identify birds by their sound: how BirdNET works, when to use a phone app, when to leave a microphone outside, and how to tell a good identification from a bad one.",
  image="17-recording-top",
  lede="Most of the birds around you are heard and never seen. Computers have become very good at telling them apart, and you can use that to get better at it yourself.",
  body=f"""
<h2 id="two-ways">Two ways to do it</h2>
<p>When something's singing right now and you want its name, use your phone. Hold it up, wait a few seconds, and read the answer. Merlin does this well. So does <a href="/apps#chirp-live">Chirp Live</a>, our free iPhone app, which also works with no signal and keeps the recording.</p>
<p>The other way is to leave a microphone outside and look at the results later. It hears the birds that come by at five in the morning, while you're at work, or in the middle of the night. It also hears the same yard every day, so after a few months you know what's normal and what isn't.</p>
<table class="stack">
<tr><th></th><th>Phone app</th><th>Listening station</th></tr>
<tr><td>Good for</td><td>This bird, here, now</td><td>Everything that visits one place</td></tr>
<tr><td>Listens</td><td>When you open it</td><td>All day and all night</td></tr>
<tr><td>Afterwards you have</td><td>A name, and maybe a recording</td><td>Every recording, a list that grows, and the time of each visit</td></tr>
<tr><td>What it takes</td><td>A phone</td><td>A <a href="/learn/backyard-bird-listening-station">Raspberry Pi and a mic</a>, or a camera you already have</td></tr>
</table>

<h2 id="birdnet">What's doing the listening</h2>
<p>Most of these tools, Chirp included, use <b>BirdNET</b>, a model from the Cornell Lab of Ornithology and Chemnitz University of Technology. It turns three seconds of sound into a picture and compares it with the thousands of birds it was taught. Then it gives each likely bird a score.</p>
<p>BirdNET does the naming. Chirp does what comes before and after: catching the sound, keeping it, checking the name against where you live and the time of year, and letting you listen to it again. The server uses BirdNET v3 unless you choose another model.</p>

<h2 id="scores">How to read a score</h2>
<p>A score is how sure the model is. It says nothing about how clear the recording is, and 90% doesn't mean it's right nine times in ten.</p>
<ul>
<li><b>A common bird with a high score</b> is almost always right.</li>
<li><b>A common bird with a low score</b> is usually right, and far away.</li>
<li><b>A rare bird with a low score</b> is usually wrong.</li>
<li><b>A rare bird with a high score</b> is worth getting out of your chair for. Play it, then play a known recording of the same bird.</li>
</ul>
<p>The same rare bird three mornings in a row is much better evidence than one great score.</p>
{img("17-recording-top", "A Chirp recording page with an American Goldfinch at 88% and five other species", "Thirty-five seconds in November with six kinds of bird in it. The goldfinch scored 88%.")}

<h2 id="fools">What fools it</h2>
<p>Blue Jays do a convincing Red-shouldered Hawk. Mockingbirds do everybody. A squeaky gate, a reversing truck and a barking dog have all been owls at one time or another. If a name surprises you, listen before you believe it.</p>
<p>Chirp is stricter with owls for that reason: it wants to hear a hoot at the right pitch, and in daylight it asks for a much higher score.</p>

<h2 id="learn">Learning them yourself</h2>
<p>Start with the five birds you hear most. Look at who they are on your Life List and play a few recordings of each while you make coffee. Once you know those, everything else stands out. After a month you'll catch yourself naming birds in parking lots.</p>
<p>It helps to see the sound as well as hear it. That's what <a href="/learn/bird-spectrograms">spectrograms</a> are for.</p>
""",
  cta=("Get Chirp Live, free", "https://apps.apple.com/us/app/chirp-live-bird-sound-id/id6827668744", "Look around the demo", "/demo")),

 dict(slug="bird-spectrograms", date="2026-12-31",
  title="How to read a bird spectrogram",
  card="A spectrogram is a picture of a sound. Five minutes and you'll be able to read one.",
  desc="What a spectrogram shows and how to read one: pitch, time and loudness, what common bird sounds look like, and how to spot noise. With pictures from a backyard station.",
  image="12-spectrogram",
  lede="Your ear forgets a call the moment it's over. A spectrogram keeps it still so you can look at it.",
  body=f"""
<h2 id="basics">The three things it shows</h2>
<p>Read it like sheet music. Left to right is <b>time</b>. Bottom to top is <b>pitch</b>, low notes at the bottom. Brightness is <b>loudness</b>.</p>
{img("sample-blue-jay", "Spectrogram of a Blue Jay calling, seven seconds long", "A Blue Jay in Massachusetts, seven seconds. Each stack of lines is one “jay!”.", True)}
<p>You can <a href="/about#sample-call">play that one on our front page</a> and watch the line move across.</p>

<h2 id="shapes">What the shapes mean</h2>
<table class="stack">
<tr><th>You see</th><th>You hear</th><th>Who does it</th></tr>
<tr><td>A thin line, bending</td><td>A clear whistle</td><td>Black-capped Chickadee's “fee-bee”, Northern Cardinal</td></tr>
<tr><td>A stack of lines, one above another</td><td>A nasal or harsh note</td><td>Blue Jay, White-breasted Nuthatch</td></tr>
<tr><td>A picket fence</td><td>A trill or rattle</td><td>Dark-eyed Junco, Chipping Sparrow, woodpeckers</td></tr>
<tr><td>A tall, thin stroke</td><td>A click or a chip</td><td>Many warblers and sparrows, and raindrops</td></tr>
<tr><td>Short bars right at the bottom</td><td>A hoot</td><td>Owls and doves</td></tr>
</table>
<p>The stack of lines is called harmonics. It's the same reason a violin and a flute sound different on the same note.</p>

<h2 id="low">Why owls are hard to see</h2>
<p>Most songbirds sing between about 2,000 and 8,000 Hz. A Great Horned Owl hoots at a few hundred. On a normal spectrogram that's a smudge along the bottom edge. Tap <b>Low pitch</b> on a recording in Chirp and it stretches that part out, so the hoots show up as separate bars.</p>
{img("16-owl-low-pitch", "A Great Horned Owl recording in Chirp's low-pitch view", "A Great Horned Owl at 96%, in the low-pitch view. The bright band across the top is the night's background noise.")}

<h2 id="noise">Noise has a look too</h2>
<ul>
<li><b>Wind</b> is a cloud that fills the bottom and fades upward.</li>
<li><b>Traffic</b> is a steady haze below about 1,000 Hz.</li>
<li><b>Rain</b> is thin vertical strokes everywhere, at random.</li>
<li><b>Insects</b> are a flat bright band that never stops.</li>
<li><b>Machines</b> make perfectly straight, level lines. Birds wobble.</li>
</ul>
<p>If a name looks doubtful and all you can see is haze, it's probably the haze.</p>

<h2 id="colors">The colors in Chirp</h2>
<p>When more than one bird is calling, Chirp gives each one a color and tints the seconds where it was heard. Tap a bird in the list and it plays only that part. It's the quickest way we know to learn which sound belongs to whom.</p>
{img("12-spectrogram", "A recording in Chirp with six species marked in different colors", "Six species in 35 seconds. Each color is a bird in the list underneath.")}
""",
  cta=("Open a recording in the demo", "/demo", "See what else Chirp does", "/features.html")),

 dict(slug="owls-and-night-migration", date="2026-12-31",
  title="Listening for owls and night migrants from your yard",
  card="Some of the best birds only come by in the dark. How to record them, and what to expect.",
  desc="How to record owls and migrating birds at night from your yard: microphone placement, settings for faint hoots, and what nocturnal flight calls can and can't tell you.",
  image="9-night-flight",
  lede="If there are trees near you, there may well be an owl. Leave a microphone out for a week or two and you'll find out.",
  body=f"""
<h2 id="owls">Owls</h2>
<p>In eastern North America you're mostly listening for three. The <b>Great Horned Owl</b> has a deep, even hoot, and pairs answer each other through the middle of winter. The <b>Barred Owl</b> asks “who cooks for you?”. The <b>Eastern Screech-Owl</b> doesn't screech; it whinnies, or holds one soft trill.</p>
<p>The station behind our demo is in a Massachusetts backyard. It had heard a Barred Owl 478 times by the end of December.</p>
{img("23-barred-owl", "The Barred Owl profile in Chirp with 478 detections", "478 detections in one yard.")}
<h3>Setting up for them</h3>
<ul>
<li><b>Put the mic outside.</b> Hoots are low and carry a long way, but not through a double-glazed window.</li>
<li><b>Keep it away from anything that hums.</b> A heat pump sits at the same pitch as a Great Horned Owl.</li>
<li><b>Don't filter out the low end.</b> Some recorders cut everything below 200 Hz to get rid of rumble, and the hoots go with it. Chirp's stations keep it.</li>
<li><b>Accept lower scores at night.</b> A distant owl might only score 20 or 30%. Chirp keeps separate, lower thresholds for night birds, and asks for a hoot at the right pitch so that a dog three houses down doesn't count.</li>
</ul>
<p>If you think it's missing one, look under <b>Settings → Detection → Night-Caller Near Misses</b>. It lists the owls that almost made it, with a play button.</p>

<h2 id="migration">Birds flying over</h2>
<p>Most songbirds migrate at night. On a good night in May or September thousands can pass over a town, and many of them call to each other as they go. The calls are tiny: one high note, a tenth of a second or less. For a long time the only way to study them was to sit outside with a recorder and go through it by hand.</p>
<p>Chirp uses <b>Nighthawk</b>, a model made for exactly this by Benjamin Van Doren and colleagues. It sorts calls into 82 species and groups. It learned mostly from birds of eastern North America, so that's where it does best.</p>
<h3>What you'll get</h3>
<p>Here's one night in our yard, November 10. Nighthawk found 61 calls. Three could be named to species. Seventeen went to a group of birds that sound alike, 24 to a family such as sparrows or warblers, and 17 couldn't be narrowed down at all.</p>
{img("9-night-flight", "Night Flight Calls in Chirp for November 10, with 61 calls", "One November night, late in the season.")}
<p>That's normal. Plenty of flight calls can't be told apart by experts either, and a page that named every one of them would be making it up.</p>
<h3>Before you turn it on</h3>
<ul>
<li>It's in <b>Settings → Experimental</b>, and off to begin with.</li>
<li>Each station uploads about 60–90 MB for every hour of night. The sound is deleted once it's been checked.</li>
<li>It counts calls, and calls aren't birds. One noisy sparrow can be five of them, and a silent flock is none.</li>
<li>An open sky helps. So does a mic that points up.</li>
</ul>

<h2 id="bats">And bats</h2>
<p>Bats call far above what you can hear, or what an ordinary microphone can record. You'd need an ultrasonic one that samples at 192 kHz or more. Chirp slows the calls down so you can listen, and can guess at the species. We still call that part experimental, because the guesses are sometimes confidently wrong.</p>
""",
  cta=("Build a station", "/learn/backyard-bird-listening-station", "Look at Night Calls in the demo", "/demo")),

 dict(slug="self-hosted-birdnet", date="2026-12-31",
  title="Self-hosted BirdNET: run your own bird monitoring server",
  card="One Docker container on a computer at home. What it does, what it needs, and when to use something else.",
  desc="Run BirdNET on your own server with Docker: what you need, the command, backups and remote access, and how Chirp, BirdNET-Pi and BirdNET-Go differ.",
  image="feat-grafana",
  lede="If you already have something at home that runs Docker, you can have the whole thing on your own hardware. No subscription, and nothing leaves the house unless you send it.",
  body=f"""
<h2 id="what">What you'd be running</h2>
<p>Chirp is one container. It takes in recordings from your stations and cameras, runs BirdNET on them, and serves the website and the apps. Everything it knows is in one folder: a database, the recordings and the settings.</p>
<table class="stack">
<tr><th>Image</th><th>What's in it</th></tr>
<tr><td><code>joshsalvi/chirp</code></td><td>The server. Start here.</td></tr>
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
<p>It doesn't need a graphics card. BirdNET runs on the processor.</p>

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
<li><b>Updates.</b> Pull the new image and start it again. Stations get theirs from your server, by themselves if you like, and go back to the old version if a new one doesn't start.</li>
<li><b>Backups.</b> The database is copied every day. For the recordings, use whatever backs up the rest of your files.</li>
<li><b>Getting in from outside.</b> Tailscale is built in, and it's safer than opening a port on your router.</li>
</ul>

<h2 id="connect">Connecting it to the rest of the house</h2>
<p>With MQTT and Home Assistant discovery, Chirp shows up as a device with the last bird, its score and how many species you've had today. You could flash a light when a cardinal turns up. There's a Prometheus endpoint and a Grafana dashboard if you like charts, and a transparent page for OBS if you stream your feeder.</p>
{img("feat-grafana", "Chirp's Grafana dashboard", "The dashboard that comes with the Grafana image.")}

<h2 id="others">Chirp, BirdNET-Pi or BirdNET-Go?</h2>
<p>All three are free, use BirdNET and run at home. We make one of them, so weigh this accordingly.</p>
<ul>
<li><b>BirdNET-Pi</b> puts everything on one Raspberry Pi, website included. It's the simplest to picture, there are a lot of people using it, and there's plenty written about it. A good choice for one yard and one Pi.</li>
<li><b>BirdNET-Go</b> is a single fast program that runs on almost anything. It has a lot of automation built in. Pick it if you like small tools you can wire up yourself.</li>
<li><b>Chirp</b> splits the listening from the server. That makes sense if you have more than one station, want to use cameras, share with family, or want phone, watch and TV apps.</li>
</ul>
<p>You don't have to choose, either. Chirp can bring in what a BirdNET-Go station heard. The <a href="/compare.html">comparison page</a> goes line by line.</p>
""",
  cta=("Server setup guide", "/setup.html#server", "Code on GitHub", "https://github.com/joshsalvi/chirp")),

 dict(slug="backyard-bird-records", date="2026-12-31",
  title="Keeping a record of the birds in your backyard",
  card="What a year of recordings can tell you, what it can't, and how to share it with eBird and iNaturalist.",
  desc="Track backyard birds over time: life lists, first arrivals, daily and seasonal patterns, diversity scores, and how to send your records to eBird and iNaturalist.",
  image="22-stats-hours",
  lede="A name is nice. Knowing that the wood thrush came back on the same day as last year is better.",
  body=f"""
<h2 id="what">What builds up</h2>
<p>Leave a station running and three things pile up without any work from you.</p>
<ul>
<li><b>A list.</b> Every kind of bird that's been heard, with the date of the first time.</li>
<li><b>A history.</b> When each one comes, by hour, by month and by season.</li>
<li><b>The recordings.</b> You can go back to that odd call from last April and listen again, or have a newer model listen to it.</li>
</ul>
<p>The last one matters most. A list without recordings is a list of things a computer said. With the sound, you or anyone else can check.</p>
{img("22-stats-hours", "Charts of recordings by month and by hour of day in Chirp", "Our demo yard. Birds start before dawn and go quiet by six in the evening.")}

<h2 id="read">Reading your own numbers</h2>
<p>A microphone counts calls. One Carolina Wren that won't stop can outnumber fifty geese. So “1,200 detections” isn't 1,200 birds, or even a lot of birds.</p>
<p>These hold up better:</p>
<ul>
<li><b>Days heard.</b> A bird that turns up on 25 days this month lives here.</li>
<li><b>First and last dates.</b> Arrivals and departures, year against year.</li>
<li><b>The number of species in a month</b>, compared with the same month last year. Spring against winter tells you it's spring.</li>
</ul>
<p>Move the microphone or change a setting and the numbers change too. Write it down when you do; every recording and bird has a place for notes.</p>

<h2 id="diversity">About the diversity scores</h2>
<p>Chirp shows two. One goes up when there are more species and when they're heard more evenly. The other is the chance that two calls picked at random are different birds. Ecologists use the same formulas, but on counts of birds, made by people who stand still for ten minutes. Yours come from a microphone that never sleeps. Use them to compare your yard with itself.</p>
{img("11-diversity", "Yard diversity in Chirp: 71 species, Shannon 2.50, balance 87%", "One month: 71 species.")}

<h2 id="share">Putting your records to use</h2>
<h3>eBird</h3>
<p>Export your Life List from Chirp as a file and import it at ebird.org. Look it over first and take out anything you haven't listened to yourself. eBird's records are only as good as what people send.</p>
<h3>iNaturalist</h3>
<p>Send one recording from its page in Chirp. It arrives with the sound, the time and the place, and people there will agree or suggest something else. This is the best way to settle an argument with a computer.</p>
<h3>BirdWeather</h3>
<p>Turn on sharing and your stations appear on its public map with thousands of others. You decide how sure Chirp has to be, and whether the sound goes along.</p>

<h2 id="limits">Is it science?</h2>
<p>It can help. Researchers do use recorders left in the field, and call it passive acoustic monitoring. They also test how far each microphone can hear, how often the model's wrong, and what happens when it rains. A backyard station on its own can't tell you that a bird is declining. It's good for noticing things, and for keeping the recording when you do.</p>
""",
  cta=("Look at a year in the demo", "/demo", "Build a station", "/learn/backyard-bird-listening-station")),
]

CSS = """
  .learn main { max-width: 760px; margin: 0 auto; padding: 36px 20px 72px; }
  .learn .crumbs { font-size: 14px; color: var(--ink3); margin: 0 0 18px; }
  .learn .crumbs a { color: var(--ink2); }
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
  .learn .more-list .t { font: 600 20px/1.3 var(--serif); color: #fbbf24; text-decoration: underline; text-decoration-color: rgba(251,191,36,.4); text-underline-offset: 4px; }
  .learn .more-list .d { grid-column: 1; font-size: 15.5px; line-height: 1.5; color: var(--ink2); }
  .learn .more-list .go { grid-column: 2; grid-row: 1 / span 2; font-size: 14.5px; font-weight: 600; color: #f5efe6; white-space: nowrap; }
  .learn .more-list a:hover, .learn .more-list a:focus-visible { background: #1a3323; border-color: rgba(251,191,36,.6); }
  .learn .more-list a:hover .t { text-decoration-color: currentColor; }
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
    return (f'<li><a href="/learn/{a["slug"]}"><span class="t">{a["title"]}</span><span class="d">{a["card"]}</span>'
            f'<span class="go">{minutes(a)} min read →</span></a></li>')


def main(public):
    out = Path(public)
    (out / "learn").mkdir(exist_ok=True)
    for a in ARTICLES:
        c = a["cta"]
        ext = lambda u: ' target="_blank" rel="noopener"' if u.startswith("https://") else ""
        others = "\n".join(row(x) for x in ARTICLES if x is not a)
        body = f"""<p class="crumbs"><a href="/about">Chirp</a> › <a href="/learn">Learn</a></p>
<article>
<h1>{a["title"]}</h1>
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
<p class="lede">What we've picked up from leaving microphones outside: how to build a station, how to tell what you're hearing, and what goes on in a yard at night.</p>
<ul class="more-list">
{chr(10).join(row(a) for a in ARTICLES)}
</ul>
<h2>Looking for instructions?</h2>
<p>The <a href="/setup.html">setup guide</a> covers stations, cameras and servers step by step. The <a href="/guide.html">user guide</a> goes through the app page by page, and <a href="/troubleshooting.html">troubleshooting</a> is for when something's wrong. If you'd like to see it all working first, <a href="/demo">open the demo</a>.</p>"""
    (out / "learn.html").write_text(page("Learn", hub))
    # Titles and descriptions for seo-pages.py, so they're written once.
    print("ok learn pages:", len(ARTICLES))


META = {f'learn/{a["slug"]}.html': {k: a[k] for k in ("slug", "title", "desc", "image", "date")} for a in ARTICLES}

if __name__ == "__main__":
    main(sys.argv[1])
