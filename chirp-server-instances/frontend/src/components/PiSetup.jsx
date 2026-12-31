import { useEffect, useRef, useState } from 'react'
import { Check, CheckCircle2, ChevronLeft, ChevronRight, Copy, Download, Loader2, MemoryStick, Network, Bluetooth, Terminal, RefreshCw } from 'lucide-react'
import { api } from '../lib/api'
import { hapticEvent } from '../lib/haptics'
import { hostnameFrom, networkConfig, okUsername, save, userData } from '../lib/setupCard'
import { canSeal, seal } from '../lib/seal'
import BleDeviceSetup from './BleDeviceSetup'

const origin = () => /^https?:$/.test(window.location.protocol) ? window.location.origin : undefined

export function Step({ n, title, children, done }) {
  return (
    <li className="flex gap-3">
      <span className={`flex-shrink-0 w-6 h-6 rounded-full text-xs flex items-center justify-center font-bold ${done ? 'bg-chirp-500 text-white' : 'bg-chirp-700/50 text-chirp-300'}`}>
        {done ? <Check size={13}/> : n}
      </span>
      <div className="min-w-0 flex-1">
        <p className="text-sm font-medium text-gray-200">{title}</p>
        <div className="text-sm text-gray-400 mt-1 space-y-2">{children}</div>
      </div>
    </li>
  )
}

function Field({ label, hint, ...props }) {
  return (
    <label className="block">
      <span className="block text-xs text-gray-400 mb-1">{label}</span>
      <input className="input w-full" autoCapitalize="none" autoCorrect="off" spellCheck={false} {...props}/>
      {hint && <span className="block text-xs text-gray-500 mt-1">{hint}</span>}
    </label>
  )
}

const Busy = ({ children }) => <p className="flex items-center gap-2"><Loader2 size={14} className="animate-spin flex-shrink-0"/> {children}</p>
const Problem = ({ children }) => children ? <p className="text-sm text-red-400" role="alert">{children}</p> : null

// Follows a new key until its station checks in. `known` is the set of device
// ids from before, so an existing station isn't mistaken for the new one.
function useArrival(keyId, onAdded) {
  const [state, setState] = useState({ fetched: false, device: null })
  const known = useRef(null)
  const remember = async () => { known.current = new Set((await api.devices.list().catch(() => [])).map(d => d.id)) }
  useEffect(() => {
    if (!keyId) return
    let stop = false, t
    const tick = async () => {
      try {
        const [keys, devs] = await Promise.all([api.settings.deviceKeys.list(), api.devices.list()])
        if (stop) return
        const device = devs.find(d => d.api_key_id === keyId) || devs.find(d => !known.current?.has(d.id) && d.platform?.includes('Raspberry')) || null
        setState({ fetched: !!keys.find(k => k.id === keyId)?.setup_fetched_at, device })
        if (device) { hapticEvent('success'); onAdded?.(); return }
      } catch { /* keep looking */ }
      if (!stop) t = setTimeout(tick, 8000)
    }
    t = setTimeout(tick, 4000)
    return () => { stop = true; clearTimeout(t) }
  }, [keyId])   // eslint-disable-line react-hooks/exhaustive-deps
  return [state, remember]
}

function Arrival({ made, state, waiting }) {
  if (state.device) return <p className="flex items-center gap-2 text-chirp-300"><CheckCircle2 size={15}/> {state.device.name || made.name} is connected and listening.</p>
  if (state.fetched) return <Busy>The Pi has started installing. That takes 10 to 20 minutes.</Busy>
  return <Busy>{waiting}</Busy>
}

const PARTS = ['Raspberry Pi 5 (4 GB or more) and its power supply', 'microSD card, 32 GB or larger', 'A USB microphone']

// ── A blank SD card ─────────────────────────────────────────────────────────
function CardSetup({ onAdded }) {
  const region = (navigator.language || '').split('-')[1]
  const [f, setF] = useState({ name: 'Garden Pi', ssid: '', wifiPassword: '', country: /^[A-Za-z]{2}$/.test(region || '') ? region.toUpperCase() : 'US', username: 'chirp', password: '' })
  const set = (k) => (e) => setF(x => ({ ...x, [k]: e.target.value }))
  const [made, setMade] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [state, remember] = useArrival(made?.key_id, onAdded)
  const problem = !okUsername(f.username) ? 'The username needs small letters and numbers, starting with a letter.'
    : f.password.length < 8 ? 'Give the Pi a password of at least 8 characters.'
    : f.ssid && f.wifiPassword && f.wifiPassword.length < 8 ? 'Wi-Fi passwords have at least 8 characters.' : null

  const make = async () => {
    if (problem) { setError(problem); return }
    setBusy(true); setError(null)
    try {
      await remember()
      const m = made || await api.devices.setupCode(f.name.trim() || 'Station', origin())
      let timezone
      try { timezone = Intl.DateTimeFormat().resolvedOptions().timeZone } catch { /* the Pi keeps its default */ }
      save('user-data', userData({ ...f, timezone, command: m.command }))
      setTimeout(() => save('network-config', networkConfig(f)), 600)
      setMade(m); hapticEvent('success')
    } catch (e) { setError(e.message) } finally { setBusy(false) }
  }
  return (
    <ol className="space-y-5">
      <Step n={1} title="Get the parts"><ul className="list-disc pl-4 space-y-0.5">{PARTS.map(p => <li key={p}>{p}</li>)}</ul></Step>
      <Step n={2} title="Write Raspberry Pi OS to the card">
        <p>
          On a computer, open <a href="https://www.raspberrypi.com/software/" target="_blank" rel="noopener noreferrer" className="text-chirp-400 underline">Raspberry Pi Imager</a>, choose
          your Pi and <b className="text-gray-300">Raspberry Pi OS Lite (64-bit)</b>, and write the card. When it offers to customize settings, say no. Chirp does that part.
        </p>
      </Step>
      <Step n={3} title="Make two files for the card" done={!!made}>
        <div className="grid sm:grid-cols-2 gap-3">
          <Field label="Station name" value={f.name} onChange={set('name')} maxLength={60}/>
          <Field label="Country (for Wi-Fi rules)" value={f.country} onChange={set('country')} maxLength={2}/>
          <Field label="Wi-Fi network" value={f.ssid} onChange={set('ssid')} maxLength={32} hint="Leave empty if you'll plug in a network cable."/>
          <Field label="Wi-Fi password" type="password" autoComplete="off" value={f.wifiPassword} onChange={set('wifiPassword')} maxLength={63}/>
          <Field label="Username for the Pi" value={f.username} onChange={set('username')} maxLength={31}/>
          <Field label="Password for the Pi" type="password" autoComplete="new-password" value={f.password} onChange={set('password')} maxLength={100} hint="For signing in to the Pi yourself later."/>
        </div>
        <button className="btn-primary flex items-center gap-1.5" onClick={make} disabled={busy}>
          {busy ? <Loader2 size={14} className="animate-spin"/> : <Download size={14}/>} {made ? 'Download them again' : 'Download the two files'}
        </button>
        <Problem>{error}</Problem>
        <p className="text-xs text-gray-500">Your passwords are put in the files here in your browser and aren't sent to Chirp. Anyone holding the card or the files can read them, so delete the downloads when you're done.</p>
      </Step>
      <Step n={4} title="Copy them to the card">
        <p>Take the card out and put it back in. It shows up as a drive named <b className="text-gray-300">bootfs</b>. Copy <code className="text-chirp-300">user-data</code> and <code className="text-chirp-300">network-config</code> onto it and replace the ones already there. If your computer added <code>.txt</code> to a name, take that off.</p>
      </Step>
      <Step n={5} title="Start the Pi" done={!!state.device}>
        <p>Put the card in, plug in the microphone, then the power. It sets itself up; no keyboard or screen needed.</p>
        {made && <Arrival made={made} state={state} waiting="Waiting for the Pi to come online…"/>}
        {made && !state.fetched && <p className="text-xs text-gray-500">Nothing after 10 minutes? The Wi-Fi name or password is the usual reason. You can also check on it with <code className="text-chirp-300">ssh {f.username}@{hostnameFrom(f.name)}.local</code>.</p>}
      </Step>
    </ol>
  )
}

// ── A Pi that's already on the network ──────────────────────────────────────
// The server does it itself, or asks a station on that network (`helpers`).
const here = {
  look: () => api.stations.find(),
  install: (f) => api.stations.install({ ...f, server_url: origin() }),
  status: (id) => api.stations.installStatus(id),
}
const pause = (ms) => new Promise(r => setTimeout(r, ms))
function through(station) {
  let key = null
  return {
    look: async () => {
      let t = await api.stations.findThrough(station.id)
      while (t.state === 'waiting' || t.state === 'running') { await pause(2500); t = await api.stations.task(t.id) }
      if (t.state !== 'done') throw new Error(t.error || `${station.name} couldn’t look.`)
      key = t.public_key
      return t.found
    },
    install: async ({ password, ...f }) => {
      if (!key) throw new Error('Look for the Pi again first.')
      const secret = await seal(key, password)
      key = null   // each key is for one sign-in
      return api.stations.installThrough(station.id, { ...f, secret, server_url: origin() })
    },
    status: (id) => api.stations.task(id),
  }
}

function HelperSetup({ onAdded, helpers }) {
  const [id, setId] = useState(helpers[0].id)
  const station = helpers.find(h => h.id === id) || helpers[0]
  return (
    <>
      {helpers.length > 1 && (
        <label className="block"><span className="block text-xs text-gray-400 mb-1">Which station is on the same network as the new Pi?</span>
          <select className="input w-full" value={id} onChange={e => setId(e.target.value)}>{helpers.map(h => <option key={h.id} value={h.id}>{h.name}</option>)}</select>
        </label>
      )}
      <NetworkSetup key={station.id} station={station} onAdded={onAdded}/>
    </>
  )
}

function NetworkSetup({ onAdded, station }) {
  const way = useRef(null)
  if (!way.current) way.current = station ? through(station) : here
  const [found, setFound] = useState(null)
  const [looking, setLooking] = useState(false)
  const [f, setF] = useState({ ip: '', username: '', password: '', name: 'Garden Pi' })
  const set = (k) => (e) => setF(x => ({ ...x, [k]: e.target.value }))
  const [job, setJob] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [state, remember] = useArrival(job?.key_id, onAdded)

  const look = async () => {
    setLooking(true); setError(null)
    try { setFound(await way.current.look()) } catch (e) { setError(e.message) } finally { setLooking(false) }
  }
  useEffect(() => { look() }, [])   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!job || job.state !== 'running') return
    const t = setTimeout(async () => {
      try { const j = await way.current.status(job.id); setJob(x => ({ ...x, ...j })) } catch { setJob(x => ({ ...x })) }
    }, 4000)
    return () => clearTimeout(t)
  }, [job])
  const install = async () => {
    setBusy(true); setError(null)
    try {
      await remember()
      setJob(await way.current.install({ ...f, name: f.name.trim() || 'Station' }))
      setF(x => ({ ...x, password: '' }))
    } catch (e) { setError(e.message); if (station) setFound(null) } finally { setBusy(false) }
  }
  // A station's key is good for one sign-in, so trying again starts with a new look.
  const again = () => { setJob(null); if (station) look() }
  if (job) {
    const pct = job.state === 'done' ? 100 : Math.max(4, ((job.step - 0.5) / job.steps) * 100)
    return (
      <div className="space-y-3 text-sm text-gray-400">
        <p className="font-medium text-gray-200">Setting up {job.name} at {job.host}</p>
        <div className="h-1.5 rounded-full bg-surface-700 overflow-hidden" role="progressbar" aria-valuenow={Math.round(pct)} aria-valuemin={0} aria-valuemax={100}>
          <div className="h-full bg-chirp-500 transition-all duration-700" style={{ width: `${pct}%` }}/>
        </div>
        {job.state === 'running' && <Busy>{job.label}. You can close this; it keeps going on the Pi.</Busy>}
        {job.state === 'done' && <Arrival made={job} state={state} waiting="Installed. Waiting for its first check-in…"/>}
        {job.state === 'unknown' && <><p className="text-amber-300">{job.error}</p><Arrival made={job} state={state} waiting="Waiting for its first check-in…"/></>}
        {job.state === 'failed' && <><Problem>{job.error}</Problem><button className="btn-secondary" onClick={again}>Try again</button></>}
        {job.lines?.length > 0 && job.state !== 'done' && (
          <details className="text-xs"><summary className="cursor-pointer text-gray-500">What it's doing</summary>
            <pre className="mt-2 p-3 rounded-lg bg-surface-900 overflow-x-auto text-[11px]">{job.lines.join('\n')}</pre></details>
        )}
      </div>
    )
  }
  return (
    <ol className="space-y-5">
      <Step n={1} title="Pick the Pi" done={!!f.ip}>
        <p>It needs Raspberry Pi OS (64-bit) with SSH turned on. Plug in the microphone first.</p>
        {looking ? <Busy>{station ? `${station.name} is looking. This takes up to a minute.` : 'Looking on this network…'}</Busy> : (
          <div className="space-y-1.5">
            {(found || []).map(d => (
              <button key={d.ip} type="button" disabled={!!d.station || !d.ssh} aria-pressed={f.ip === d.ip} onClick={() => setF(x => ({ ...x, ip: d.ip }))}
                      className={`w-full text-left rounded-lg border px-3 py-2 flex items-center justify-between gap-3 disabled:opacity-50 ${f.ip === d.ip ? 'border-chirp-500 bg-chirp-700/30' : 'border-surface-600 hover:border-surface-500'}`}>
                <span className="min-w-0"><b className="text-gray-200 font-medium">{(d.hostname || (d.sure === false ? 'A Linux computer' : 'Raspberry Pi')).replace(/\.local$/, '')}</b> <span className="text-xs text-gray-500">{d.ip}</span></span>
                <span className="text-xs text-gray-500 flex-shrink-0">{d.station ? `Already here: ${d.station}` : !d.ssh ? 'SSH is off' : d.chirp ? 'Has Chirp' : d.sure === false ? 'Might be a Pi' : 'Ready'}</span>
              </button>
            ))}
            {found?.length === 0 && <p>No Raspberry Pi turned up. Type its address below; your router's app lists it.</p>}
            <button type="button" className="text-xs text-chirp-400 flex items-center gap-1" onClick={look}><RefreshCw size={11}/> Look again</button>
          </div>
        )}
        <Field label="Address" placeholder="192.168.1.50" inputMode="decimal" value={f.ip} onChange={set('ip')}/>
      </Step>
      <Step n={2} title="Sign in to it">
        <div className="grid sm:grid-cols-2 gap-3">
          <Field label="Username on the Pi" value={f.username} onChange={set('username')} autoComplete="off"/>
          <Field label="Password on the Pi" type="password" value={f.password} onChange={set('password')} autoComplete="off"/>
          <Field label="Station name" value={f.name} onChange={set('name')} maxLength={60}/>
        </div>
        <p className="text-xs text-gray-500">The ones you chose when you wrote the SD card. {station ? `Your browser locks the password so that only ${station.name} can open it, and it isn’t kept.` : "Chirp uses the password for this setup and doesn't keep it."}</p>
      </Step>
      <li className="pl-9 space-y-2">
        <button className="btn-primary flex items-center gap-1.5" onClick={install} disabled={busy || looking || !f.ip || !f.username || !f.password}>
          {busy ? <Loader2 size={14} className="animate-spin"/> : <Download size={14}/>} Install Chirp on it
        </button>
        <Problem>{error}</Problem>
      </li>
    </ol>
  )
}

// ── One command ─────────────────────────────────────────────────────────────
function CommandSetup({ onAdded }) {
  const [name, setName] = useState('')
  const [made, setMade] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [state, remember] = useArrival(made?.key_id, onAdded)
  const make = async () => {
    setBusy(true); setError(null)
    try { await remember(); setMade(await api.devices.setupCode(name.trim() || 'Station', origin())); hapticEvent('success') }
    catch (e) { setError(e.message) } finally { setBusy(false) }
  }
  return (
    <ol className="space-y-5">
      <Step n={1} title="Open a terminal on the Pi">
        <p>It needs Raspberry Pi OS (64-bit) and a network connection. From your computer: <code className="text-chirp-400">ssh YOUR-USERNAME@raspberrypi.local</code></p>
      </Step>
      <Step n={2} title="Run one command" done={state.fetched || !!state.device}>
        {!made ? (
          <div className="flex gap-2 items-end">
            <div className="flex-1"><Field label="Station name" placeholder="Garden Pi" maxLength={60} value={name} onChange={e => setName(e.target.value)} onKeyDown={e => e.key === 'Enter' && make()}/></div>
            <button className="btn-primary flex items-center gap-1.5" onClick={make} disabled={busy}>{busy ? <Loader2 size={14} className="animate-spin"/> : <Terminal size={14}/>} Make command</button>
          </div>
        ) : <Command text={made.command} expires={made.expires_at}/>}
        <Problem>{error}</Problem>
      </Step>
      <Step n={3} title="Wait for it to check in" done={!!state.device}>
        {made ? <Arrival made={made} state={state} waiting="Waiting for the Pi to run the command…"/> : <p>Installing takes 10 to 20 minutes. The station shows up here when it's running.</p>}
      </Step>
    </ol>
  )
}

export function Command({ text, expires }) {
  const [copied, setCopied] = useState(false)
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); setCopied(true); hapticEvent('success'); setTimeout(() => setCopied(false), 1800) } catch { /* no clipboard */ }
  }
  const until = new Date(expires).toLocaleString(undefined, { weekday: 'short', hour: 'numeric', minute: '2-digit' })
  return (
    <div className="space-y-2">
      <div className="flex gap-2 items-stretch">
        <code className="flex-1 min-w-0 rounded-lg bg-surface-900 border border-surface-600 px-3 py-2 text-xs text-chirp-300 break-all select-all">{text}</code>
        <button className="btn-secondary flex items-center gap-1.5 flex-shrink-0" onClick={copy}>{copied ? <><Check size={13}/> Copied</> : <><Copy size={13}/> Copy</>}</button>
      </div>
      <p className="text-xs text-gray-500">Works until {until}. Keep it private: it carries the station's key.</p>
    </div>
  )
}

const WAYS = {
  card: { icon: MemoryStick, title: 'A new Pi and a blank SD card', text: 'Chirp makes two files for the card. The Pi does the rest when you switch it on.', View: CardSetup },
  network: { icon: Network, title: "A Pi that's already on this network", text: 'Pick it from a list, sign in once, and Chirp installs everything.', View: NetworkSetup },
  helper: { icon: Network, title: 'A Pi near a station you already have', text: 'Your station finds it, signs in once and installs Chirp.', View: HelperSetup },
  bluetooth: { icon: Bluetooth, title: 'A Chirp station with no Wi-Fi', text: 'Give it your Wi-Fi over Bluetooth, for a new network or a changed password.', View: BleDeviceSetup },
  command: { icon: Terminal, title: 'A Pi that already runs Raspberry Pi OS', text: 'Paste one line into its terminal. Works from anywhere.', View: CommandSetup },
}

export default function PiSetup({ onAdded, onManualKey }) {
  const [way, setWay] = useState(null)
  const [network, setNetwork] = useState(null)
  const [helpers, setHelpers] = useState([])
  useEffect(() => { api.stations.network().then(r => { setNetwork(!!r.available); setHelpers(canSeal() ? r.helpers || [] : []) }).catch(() => {}) }, [])
  if (way) {
    const { View, title } = WAYS[way]
    return (
      <div className="p-5 space-y-4">
        <button type="button" onClick={() => setWay(null)} className="text-xs text-gray-400 hover:text-gray-200 flex items-center gap-1"><ChevronLeft size={13}/> Other ways</button>
        <h3 className="text-sm font-semibold text-gray-200">{title}</h3>
        <View onAdded={onAdded} helpers={helpers}/>
      </div>
    )
  }
  return (
    <div className="p-5 space-y-2.5">
      <p className="text-sm text-gray-400 pb-1">What are you starting with?</p>
      {Object.entries(WAYS).filter(([k]) => k === 'network' ? network : k === 'helper' ? helpers.length > 0 : true).map(([k, w]) => (
        <button key={k} type="button" onClick={() => setWay(k)} className="w-full text-left rounded-xl border border-surface-600 hover:border-chirp-600 px-4 py-3 flex items-center gap-3 transition-colors">
          <w.icon size={18} className="text-chirp-400 flex-shrink-0"/>
          <span className="min-w-0 flex-1"><span className="block text-sm font-medium text-gray-200">{w.title}</span><span className="block text-xs text-gray-400 mt-0.5">{w.text}</span></span>
          <ChevronRight size={15} className="text-gray-500 flex-shrink-0"/>
        </button>
      ))}
      {network === false && <p className="text-xs text-gray-500 pt-1">This site can’t see the devices on your home network, so the Pi contacts it instead. You don’t need to open anything on your router.</p>}
      {onManualKey && <p className="text-xs text-gray-500 pt-1">Setting up <code>config.yaml</code> by hand? <button type="button" className="underline text-chirp-400" onClick={onManualKey}>Make a device key</button>.</p>}
    </div>
  )
}
