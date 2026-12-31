import { Link } from 'react-router-dom'
import { useState, useEffect } from 'react'
import { ArrowLeft, ArrowRight, ExternalLink } from 'lucide-react'
import ChirpLogo from './ChirpLogo'
import { isApp } from '../native'

// The getting started guide. Each section is short text plus rows that open
// the page they talk about. Longer versions live at ourchirp.com/guide.html
// and ourchirp.com/setup.html.

const P = ({ children }) => <p className="text-sm" style={{ color: 'var(--text-secondary)', lineHeight: 1.7 }}>{children}</p>
const Go = ({ to, children }) => <Link to={to} style={{ color: 'var(--accent-400)' }}>{children}</Link>
const Site = ({ page, children }) => (
  <a href={`https://ourchirp.com/${page}`} target="_blank" rel="noopener" style={{ color: 'var(--accent-400)' }}>{children}</a>
)
const H = ({ children }) => <h3 className="text-sm font-semibold pt-1" style={{ color: 'var(--text-primary)' }}>{children}</h3>


// name, what it does, and where to do it
function Rows({ items }) {
  return (
    <div className="rounded-xl overflow-hidden" style={{ border: '1px solid var(--border-subtle)' }}>
      {items.map(({ name, text, to, link }, i) => (
        <div key={name} className="px-4 py-3" style={{ borderTop: i ? '1px solid var(--border-subtle)' : 'none' }}>
          <p className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>{name}</p>
          <p className="text-sm mt-0.5" style={{ color: 'var(--text-secondary)', lineHeight: 1.6 }}>{text}</p>
          {to && <Link to={to} className="inline-flex items-center gap-1 text-xs font-medium mt-1.5" style={{ color: 'var(--accent-400)' }}>{link || 'Open'} <ArrowRight size={11}/></Link>}
        </div>
      ))}
    </div>
  )
}

const SECTIONS = [
  {
    id: 'station', title: 'Set up a station',
    body: <>
      <P>
        A station is a Raspberry Pi with a USB microphone. It sits somewhere dry in the yard and listens all day.
        You'll want a Pi 5, its power supply, a memory card and a mic. If you'd rather start with a camera you already
        have, a Haikubox or a Bird Buddy, skip ahead to connecting other things.
      </P>
      <P>
        Go to <Go to="/devices">Devices</Go> and choose Add a station. Chirp asks what you're starting with:
      </P>
      <Rows items={[
        { name: 'A new Pi and a blank card', text: 'Chirp makes two small files for the memory card, with your Wi-Fi in them. Copy them over, switch the Pi on, and it installs everything and shows up here. No keyboard or screen.' },
        { name: 'A Pi that\'s already on your network', text: 'Pick it from the list, sign in to it once, and Chirp installs itself. You need a Chirp server at home, or a station that’s already running on the same network.' },
        { name: 'A station that lost its Wi-Fi', text: 'New router or new password? Stand next to the station and give it the new one over Bluetooth.' },
        { name: 'One command', text: 'Happy in a terminal? Paste a single line on the Pi.', to: '/devices', link: 'Add a station' },
      ]}/>
      <P>
        Installing takes 10 to 20 minutes. Put the microphone somewhere dry, away from the fridge and the air
        conditioner. Windows block a lot more sound than you'd think, so outside under an eave beats inside behind glass.
      </P>
      <H>Keeping it up to date</H>
      <P>
        Each station's page on Devices shows which version it has. Press Update, or tick the box and it updates by
        itself between noon and 4 PM, when birds are quiet. If a new version doesn't start, the station goes back to the
        old one. You can also go back yourself.
      </P>
    </>,
  },
  {
    id: 'first', title: 'Your first few days',
    body: <>
      <P>
        Birds show up on the <Go to="/">Dashboard</Go> within a minute of calling. Tap one to hear it. Every recording
        page has the sound, the spectrogram (a picture of the sound, low notes at the bottom), and a score for each bird.
      </P>
      <P>
        The score is how sure the model is. It isn't a grade for the recording. A 95% robin is a robin. A 30% bird
        you've never seen in your county probably isn't there, so listen before you believe it. If the recording is
        windy, switch it from Original to Enhanced and the rumble drops away.
      </P>
      <Rows items={[
        { name: 'Wrong bird?', text: 'Open the recording and try Re-analyze, or add a note with what you think it was. If it isn\'t a bird at all, delete it and the counts follow.', to: '/recordings', link: 'Recordings' },
        { name: 'Worth keeping?', text: 'Save it. Saved recordings are never cleaned up, however full the disk gets.' },
        { name: 'Want to show someone?', text: 'Share makes a page anyone can open. It never says where you live.' },
      ]}/>
    </>,
  },
  {
    id: 'pages', title: 'Where things are',
    body: <>
      <Rows items={[
        { name: 'Recordings', text: 'Everything your stations heard. Filter by bird, day, time of day, station or score.', to: '/recordings' },
        { name: 'Live Detect', text: 'Uses the microphone of the phone or computer in front of you. Good for a walk.', to: '/live-detect' },
        { name: 'Life List', text: 'Every bird you\'ve heard so far, with the date you first did. Exports to eBird.', to: '/library' },
        { name: 'Field Guide', text: 'What people report near you this month, and which of those you haven\'t heard yet.', to: '/regional' },
        { name: 'Statistics', text: 'When birds call, which days were busiest, and how your list has grown.', to: '/statistics' },
      ]}/>
      <P>
        Tap any bird's name for its profile: photos, range maps, when it's around, and every recording you have of it.
      </P>
    </>,
  },
  {
    id: 'tweaks', title: 'Settings worth changing',
    body: <>
      <P>Chirp works without touching any of these. If you change only one, make it the first.</P>
      <Rows items={[
        { name: 'Your location', text: 'Without it, Chirp doesn\'t know which birds live near you and will happily report a bird from another continent.', to: '/settings?tab=site', link: 'General' },
        { name: 'Too many wrong birds, or too few', text: 'Raise or lower "Lowest confidence to show". It only hides, so nothing is lost and you can move it back.', to: '/settings?tab=site', link: 'What everyone sees' },
        { name: 'Missing the owls', text: 'Owls are faint and score low. Give them a threshold of their own under Night-Caller Thresholds, and look through the near misses to see what\'s being left out.', to: '/settings?tab=detection', link: 'Detection' },
        { name: 'Quiet recordings', text: 'Open the station on Devices and turn up the input gain a few dB at a time. Too high and loud birds distort.', to: '/devices', link: 'Devices' },
        { name: 'The disk is filling up', text: 'Turn on compression, which saves space without losing anything, then archive old sound after a few months. The birds still count.', to: '/settings?tab=storage', link: 'Storage & Backup' },
        { name: 'Alerts', text: 'Get told about a new bird, or one you\'re waiting for. Everyone picks their own.', to: '/settings?tab=mine', link: 'My Notifications' },
        { name: 'How it looks', text: 'Themes, bird names in other languages, and a simple or a detailed Dashboard.', to: '/settings?tab=appearance', link: 'Appearance' },
      ]}/>
      <P>Can't find something? The search box in Settings looks through the help text too.</P>
    </>,
  },
  {
    id: 'connect', title: 'Connect other things',
    body: <>
      <P>These are all in <Go to="/settings?tab=integrations">Settings → Integrations</Go> unless it says otherwise. None are required.</P>
      <H>Bring birds in</H>
      <Rows items={[
        { name: 'Home cameras', text: 'Any camera with an RTSP stream and a microphone can be a station: UniFi, Reolink, Tapo and most others. A small program on a computer at home listens to them and sends only the birds.', to: '/devices', link: 'Add a camera' },
        { name: 'BirdNET-Go', text: 'Type its address and Chirp picks up its clips every 5 minutes.' },
        { name: 'BirdWeather or a PUC', text: 'Copy the station token from app.birdweather.com. Chirp brings in the sound and listens to it again.' },
        { name: 'Haikubox', text: 'Enter the serial number. You get the birds and times; Haikubox doesn\'t share the sound.' },
        { name: 'Bird Buddy', text: 'Sign in with your Bird Buddy account and the videos from your feeder get checked for birdsong.' },
      ]}/>
      <H>Send birds out</H>
      <Rows items={[
        { name: 'eBird', text: 'A free key from ebird.org fills in the Field Guide. To add your birds to your eBird list, export them from the Life List.', to: '/library', link: 'Life List' },
        { name: 'iNaturalist', text: 'Add your token on the Account page, then send a recording from its page. People there will check the name.', to: '/profile', link: 'Account' },
        { name: 'BirdWeather\'s map', text: 'Shares what your stations hear, with or without the sound. Use a different BirdWeather station from the one you import.' },
        { name: 'Home Assistant', text: 'Fill in your MQTT broker and turn on discovery. Chirp appears as a device with the last bird and today\'s counts, so you can flash a light when the cardinal turns up.' },
        { name: 'OBS', text: 'A see-through page with the latest birds, for a feeder stream.' },
        { name: 'Prometheus and Grafana', text: 'Numbers for your own charts, with a ready-made dashboard.' },
      ]}/>
      <H>Optional AI writing</H>
      <P>
        Chirp names birds without any AI account. If you'd like a short journal of each day, or a second opinion on a
        spectrogram, add a key from Anthropic, OpenAI or Google in <Go to="/settings?tab=ai">AI Features</Go>, or point it at
        Ollama on a computer of yours, which is free.
      </P>
    </>,
  },
  {
    id: 'trouble', title: 'If something\'s off',
    body: <>
      <Rows items={[
        { name: 'No birds at all', text: 'Look at the station on Devices. If it hasn\'t checked in lately, it\'s the power or the Wi-Fi. If it has, run the microphone check: the level should jump when you clap.', to: '/devices', link: 'Devices' },
        { name: 'Lots of "Unknown"', text: 'Usually wind, traffic or people. Move the mic, or have Chirp delete the empty ones.', to: '/settings?tab=storage', link: 'Empty Recordings' },
        { name: 'The same bird over and over', text: 'Add some rest between recordings, so one keen wren doesn\'t fill the page.', to: '/settings?tab=detection', link: 'Recording defaults' },
        { name: 'Alerts don\'t arrive', text: 'Send yourself a test. On an iPhone, Chirp has to be the app or on your home screen.', to: '/settings?tab=mine', link: 'My Notifications' },
      ]}/>
      <P>
        There's a longer list in the <Site page="troubleshooting.html">troubleshooting guide</Site>. Still stuck? Write to
        support from your <Go to="/profile">Account</Go> page.
      </P>
    </>,
  },
  {
    id: 'phone', title: 'Put Chirp on your phone', web: true,
    body: <>
      <H>iPhone or iPad</H>
      <P>
        There's an iPhone app, with an Apple Watch app included; the link is on your <Go to="/profile">Account</Go> page.
        Without it, open Chirp in Safari, tap Share, then Add to Home Screen.
      </P>
      <H>Android</H>
      <P>Open Chirp in Chrome, tap the ⋮ menu, then Add to Home Screen or Install App.</P>
      <H>Computer</H>
      <P>In Chrome or Edge, click the install icon at the end of the address bar.</P>
    </>,
  },
].filter(s => !(s.web && isApp()))

export default function Tutorial() {
  const [onStartup, setOnStartup] = useState(localStorage.getItem('chirp_tutorial_disabled') !== '1')

  // App.jsx opens this page at most every 12 hours until it's turned off.
  useEffect(() => {
    if (localStorage.getItem('chirp_tutorial_disabled') !== '1') localStorage.setItem('chirp_tutorial_shown', String(Date.now()))
  }, [])
  const flip = on => {
    setOnStartup(on)
    if (on) { localStorage.removeItem('chirp_tutorial_disabled'); return }
    localStorage.setItem('chirp_tutorial_disabled', '1')
    // Safari can drop the flag after a week; a date far ahead still holds.
    localStorage.setItem('chirp_tutorial_shown', String(Date.now() + 100 * 365 * 864e5))
  }

  const jump = id => {
    const el = document.getElementById(id)
    const calm = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
    el?.scrollIntoView({ behavior: calm ? 'auto' : 'smooth', block: 'start' })
  }

  return (
    <div className="page-root max-w-2xl mx-auto">
      <Link to="/" className="btn-ghost mb-4 inline-flex items-center gap-1.5 text-sm"><ArrowLeft size={14}/> Dashboard</Link>

      <div className="flex items-center gap-4 mb-3">
        <ChirpLogo size={44}/>
        <h1 className="font-display text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>Getting started</h1>
      </div>
      <P>
        Chirp listens for birds, tells you who's calling and keeps the recording. This page covers setting up a station,
        the settings people change most, and hooking Chirp up to other things you have.
      </P>

      <ol className="my-5 grid grid-cols-1 sm:grid-cols-2 gap-x-6">
        {SECTIONS.map((s, i) => (
          <li key={s.id}>
            <button onClick={() => jump(s.id)} className="py-1.5 text-sm text-left hover:underline" style={{ color: 'var(--accent-400)' }}>
              {i + 1}. {s.title}
            </button>
          </li>
        ))}
      </ol>

      <div className="space-y-5">
        {SECTIONS.map((s, i) => (
          <section key={s.id} id={s.id} className="card p-5 md:p-6 space-y-3" style={{ scrollMarginTop: 16 }}>
            <h2 className="font-display text-xl font-semibold" style={{ color: 'var(--text-primary)' }}>{i + 1}. {s.title}</h2>
            {s.body}
          </section>
        ))}
      </div>

      <label className="card flex items-center justify-between gap-4 p-4 mt-5 cursor-pointer">
        <span>
          <span className="block text-sm font-medium" style={{ color: 'var(--text-primary)' }}>Open this page when I start Chirp</span>
          <span className="block text-xs mt-0.5" style={{ color: 'var(--text-tertiary)' }}>Twice a day at most. You can always find it on your Account page.</span>
        </span>
        <input type="checkbox" className="toggle flex-shrink-0" checked={onStartup} onChange={e => flip(e.target.checked)}/>
      </label>

      <p className="text-sm mt-5" style={{ color: 'var(--text-secondary)' }}>
        Want more detail? Read the <Site page="guide.html">full guide <ExternalLink size={11} className="inline"/></Site> or
        the <Site page="setup.html">setup page <ExternalLink size={11} className="inline"/></Site>.
      </p>
    </div>
  )
}
