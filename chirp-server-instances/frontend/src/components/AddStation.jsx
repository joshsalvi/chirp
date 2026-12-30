import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { X, Copy, Check, Radio, Terminal, Loader2, CheckCircle2, ExternalLink, Camera } from 'lucide-react'
import { api } from '../lib/api'
import { hapticEvent } from '../lib/haptics'
import LevelMeter from './LevelMeter'
import installCommands from '../lib/installCommands.json'   // made by scripts/install-commands.py

// Add a station: one name, one command to paste on the Pi. The dialog then
// follows along: script downloaded → installing → station checked in.
// "A camera" instead makes a key for the Chirp Network Bridge and shows the
// container settings; the camera's address stays in this browser.

const CAMERA_PATHS = [
  ['Reolink', 'rtsp://USER:PASSWORD@CAMERA-IP:554/h264Preview_01_main'],
  ['TP-Link Tapo', 'rtsp://USER:PASSWORD@CAMERA-IP:554/stream1 (camera account from the Tapo app)'],
  ['Hikvision', 'rtsp://USER:PASSWORD@CAMERA-IP:554/Streaming/Channels/101'],
  ['Amcrest / Dahua', 'rtsp://USER:PASSWORD@CAMERA-IP:554/cam/realmonitor?channel=1&subtype=0'],
  ['UniFi Protect', 'turn on RTSP for the camera in Protect and copy its rtsps:// address'],
  ['Frigate / go2rtc', 'rtsp://SERVER-IP:8554/CAMERA-NAME'],
]

function shq(v) { return "'" + String(v).replace(/'/g, "'\\''") + "'" }
function psq(v) { return "'" + String(v).replace(/'/g, "''") + "'" }   // PowerShell

// A stream address pasted into the name field would be stored on the server as
// the station's name (with the camera password in it), so it's moved to step 3.
const looksLikeAddress = (s) => /:\/\/|^\s*rtsps?:|^\s*\S+:\S+@/i.test(s || '')
const isExampleAddress = (s) => /CAMERA-IP|USER:PASSWORD/i.test(s || '')

function CameraSetup({ onAdded }) {
  const [name, setName] = useState('')
  const [streamUrl, setStreamUrl] = useState('')
  const [moved, setMoved] = useState(false)
  const onName = (v) => {
    if (looksLikeAddress(v)) { setStreamUrl(v.trim()); setName(''); setMoved(true); return }
    setName(v)
  }
  const [made, setMade] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [copied, setCopied] = useState(false)
  const [device, setDevice] = useState(null)
  const known = useRef(null)

  const make = async () => {
    if (looksLikeAddress(name)) { onName(name); return }
    setBusy(true); setError(null)
    try {
      const origin = /^https?:$/.test(window.location.protocol) ? window.location.origin : undefined
      known.current = new Set((await api.devices.list().catch(() => [])).map(d => d.id))
      setMade(await api.devices.cameraKey(name.trim() || 'Camera', origin))
      hapticEvent('success')
    } catch (e) { setError(e.message) } finally { setBusy(false) }
  }
  // Once connected, follow the camera's level from the bridge's check-ins.
  useEffect(() => {
    if (!device) return
    let stop = false
    const tick = async () => {
      const d = (await api.devices.list().catch(() => [])).find(x => x.id === device.id)
      if (stop) return
      if (d) setDevice(d)
      setTimeout(tick, 10000)
    }
    const t = setTimeout(tick, 10000)
    return () => { stop = true; clearTimeout(t) }
  }, [device?.id])   // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!made || device) return
    let stop = false
    const tick = async () => {
      const fresh = (await api.devices.list().catch(() => [])).find(d => !known.current?.has(d.id))
      if (stop) return
      if (fresh) { setDevice(fresh); hapticEvent('success'); onAdded?.(); return }
      setTimeout(tick, 8000)
    }
    const t = setTimeout(tick, 6000)
    return () => { stop = true; clearTimeout(t) }
  }, [made, device])

  const [os, setOs] = useState(() => guessOs() === 'windows' ? 'windows' : 'linux')
  const url = streamUrl.trim()
  const urlOk = !!url && !isExampleAddress(url)
  const quote = os === 'windows' ? psq : shq
  const command = made && urlOk ? [
    'docker run -d --name chirp-bridge --restart unless-stopped',
    `-e CHIRP_SERVER_URL=${quote(made.server)}`,
    `-e CAMERA_NAME=${quote(made.name)}`,
    `-e CAMERA_URL=${quote(url)}`,
    `-e STATION_KEY=${quote(made.key)}`,
    'joshsalvi/chirp-bridge',
  ].join(os === 'windows' ? ' `\n  ' : ' \\\n  ') : ''
  const copy = async () => {
    try { await navigator.clipboard.writeText(command); setCopied(true); setTimeout(() => setCopied(false), 1800) } catch { /* no clipboard */ }
  }
  return (
    <ol className="p-5 space-y-5">
      <Step n={1} title="Check the camera">
        <p>Any camera or NVR with an RTSP stream that includes audio works. Turn on the microphone or audio recording in the camera's app,
          and RTSP if it's a setting. If the audio setting offers AAC, choose it: 8 kHz voice audio cuts off high-pitched birds.</p>
        <details className="text-xs">
          <summary className="cursor-pointer text-gray-300">Stream addresses by brand</summary>
          <ul className="mt-2 space-y-1">{CAMERA_PATHS.map(([b, u]) => <li key={b}><b className="text-gray-300">{b}:</b> <code className="text-chirp-300 break-all">{u}</code></li>)}</ul>
        </details>
      </Step>
      <Step n={2} title="Name it and make a key" done={!!made}>
        {!made ? (
          <div className="space-y-2">
            <label className="block text-xs text-gray-500" htmlFor="camera-name">Camera name</label>
            <div className="flex gap-2">
              <input id="camera-name" className="input flex-1" placeholder="Backyard camera" maxLength={60}
                     value={name} onChange={e => onName(e.target.value)} onKeyDown={e => e.key === 'Enter' && make()}/>
              <button className="btn-primary flex items-center gap-1.5" onClick={make} disabled={busy}>
                {busy ? <Loader2 size={14} className="animate-spin"/> : <Camera size={14}/>} Make key
              </button>
            </div>
          </div>
        ) : <p>Key made for <b className="text-gray-300">{made.name}</b>. It's shown only here; keep it private.</p>}
        {moved && !made && <p className="text-xs text-amber-300">That was the stream address, so it's moved to step 3 and stays in this browser. Give the camera a plain name here.</p>}
      </Step>
      <Step n={3} title="Run the Chirp Network Bridge at home" done={!!device}>
        {!made ? <p>The bridge is a small container that runs on any computer at home that's always on (Unraid, a NAS, a Pi, a Mac or PC with Docker). It sends only the moments with sound; no port forwarding.</p> : (
          <div className="space-y-2">
            <label className="block text-xs text-gray-500" htmlFor="camera-url">Camera stream address (stays in this browser)</label>
            <input id="camera-url" className="input w-full text-xs" placeholder="rtsp://user:password@192.168.1.50:554/stream1"
                   value={streamUrl} onChange={e => setStreamUrl(e.target.value)} autoCapitalize="none" autoCorrect="off" spellCheck={false}/>
            {!url && <p className="text-xs text-amber-300">Paste the camera's stream address here to finish the command.</p>}
            {url && !urlOk && <p className="text-xs text-amber-300">That's the example address. Replace it with your camera's.</p>}
            <p className="text-xs"><b className="text-gray-300">Unraid:</b> Apps → search <b className="text-gray-300">Chirp-Bridge</b>, then fill in the four fields with the values below.</p>
            <p className="text-xs"><b className="text-gray-300">Any other computer with Docker:</b></p>
            <OsTabs options={['linux', 'windows']} labels={{ linux: 'Linux or macOS', windows: 'Windows (PowerShell)' }} value={os} onChange={setOs}/>
            <div className="flex gap-2 items-stretch">
              <code className="flex-1 min-w-0 rounded-lg bg-surface-900 border border-surface-600 px-3 py-2 text-[11px] text-chirp-300 whitespace-pre-wrap break-all select-all">{command || 'The command appears once the stream address is in.'}</code>
              <button className="btn-secondary flex items-center gap-1.5 flex-shrink-0 self-start" onClick={copy} disabled={!command}>
                {copied ? <><Check size={13}/> Copied</> : <><Copy size={13}/> Copy</>}
              </button>
            </div>
            {urlOk && <p className="text-xs text-gray-500">To check a camera first: <code className="text-chirp-300 break-all">docker run --rm joshsalvi/chirp-bridge --probe {quote(url)}</code></p>}
            <p className="text-xs text-gray-500">Don't know the address? <code className="text-chirp-300 break-all">docker run --rm joshsalvi/chirp-bridge --find CAMERA-IP USER PASSWORD</code> tries the usual ones and prints the one with audio.</p>
            {device ? (
              <div className="space-y-1">
                <p className="flex items-center gap-2 text-chirp-300"><CheckCircle2 size={15}/> {device.name} is connected.</p>
                {device.source_status?.state === 'connected'
                  ? <p className="flex items-center gap-2 text-xs">Sound level <LevelMeter db={device.source_status.level_dbfs}/> <span className="text-gray-500">(clap near the camera; it updates every 10 s)</span></p>
                  : device.source_status?.error && <p className="text-xs text-red-400">{device.source_status.error}</p>}
                {(device.source_status?.advice || []).map(a => <p key={a} className="text-xs text-amber-300/90">{a}</p>)}
              </div>
            )
              : <p className="flex items-center gap-2"><Loader2 size={14} className="animate-spin"/> Waiting for the bridge to connect…</p>}
          </div>
        )}
      </Step>
      {error && <p className="text-sm text-red-400">{error}</p>}
    </ol>
  )
}

const OS_LABELS = { linux: 'Linux', macos: 'macOS', windows: 'Windows', unraid: 'Unraid', ha: 'Home Assistant' }

function guessOs() {
  const ua = navigator.userAgent
  if (/Windows NT/.test(ua)) return 'windows'
  return /Macintosh/.test(ua) && !(navigator.maxTouchPoints > 1) ? 'macos' : 'linux'
}

function OsTabs({ options, labels = OS_LABELS, value, onChange }) {
  return (
    <div className="flex flex-wrap gap-1.5" role="group" aria-label="Which system">
      {options.map(o => (
        <button key={o} type="button" aria-pressed={value === o} onClick={() => onChange(o)}
                className={`${value === o ? 'btn-primary' : 'btn-secondary'} text-xs px-3 py-1.5`}>{labels[o]}</button>
      ))}
    </div>
  )
}

const PARTS = [
  'Raspberry Pi 5 (4 GB or more) with its power supply',
  'microSD card, 32 GB or larger',
  'USB microphone (ReSpeaker or any USB mic)',
  'Optional: Google Coral accelerator, a weatherproof case',
]

function Step({ n, title, children, done }) {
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

// Cameras through the Chirp Network Bridge's own page: run it once, pair it
// with a one-time code, then add cameras there. Their addresses stay on the bridge.
function BridgeSetup({ onAdded }) {
  const [name, setName] = useState('Network bridge')
  const [made, setMade] = useState(null)
  const [paired, setPaired] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [copied, setCopied] = useState('')
  const [now, setNow] = useState(Date.now())
  const [os, setOs] = useState(guessOs)
  const make = async () => {
    setBusy(true); setError(null)
    try {
      const origin = /^https?:$/.test(window.location.protocol) ? window.location.origin : undefined
      setMade(await api.devices.bridgeCode(name.trim() || 'Network bridge', origin)); setPaired(null)
      hapticEvent('success')
    } catch (e) { setError(e.message) } finally { setBusy(false) }
  }
  useEffect(() => {
    if (!made || paired) return
    let stop = false
    const tick = async () => {
      try {
        const b = (await api.bridges.list()).find(x => x.id === made.bridge_id)
        if (stop) return
        if (b?.paired) { setPaired(b); hapticEvent('success'); onAdded?.(); return }
      } catch { /* keep polling */ }
      if (!stop) setTimeout(tick, 4000)
    }
    const t = setTimeout(tick, 3000)
    return () => { stop = true; clearTimeout(t) }
  }, [made, paired])
  useEffect(() => { if (!made || paired) return; const t = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(t) }, [made, paired])
  const left = made ? Math.max(0, Math.round((new Date(made.expires_at).getTime() - now) / 1000)) : 0
  const copy = async (text, what) => {
    try { await navigator.clipboard.writeText(text); setCopied(what); setTimeout(() => setCopied(''), 1600) } catch { /* no clipboard */ }
  }
  const Copyable = ({ text, what, mono = true }) => (
    <div className="flex gap-2 items-start">
      <code className={`flex-1 min-w-0 rounded-lg bg-surface-900 border border-surface-600 px-3 py-2 ${mono ? 'text-[11px]' : 'text-base tracking-wide'} text-chirp-300 whitespace-pre-wrap break-all select-all`}>{text}</code>
      <button className="btn-secondary flex items-center gap-1.5 flex-shrink-0" onClick={() => copy(text, what)}>
        {copied === what ? <><Check size={13}/> Copied</> : <><Copy size={13}/> Copy</>}</button>
    </div>
  )
  return (
    <ol className="p-5 space-y-5">
      <Step n={1} title="Run the bridge once">
        <p>On a computer that stays on, on the same network as your cameras.</p>
        <OsTabs options={['linux', 'macos', 'windows', 'unraid', 'ha']} value={os} onChange={setOs}/>
        {installCommands.bridge[os] && <Copyable text={installCommands.bridge[os]} what="run"/>}
        {(os === 'macos' || os === 'windows') && <p className="text-xs text-gray-500">Needs Docker Desktop{os === 'windows' ? '; run it in PowerShell' : ''}. Its network search can't see past Docker Desktop, so type the camera's address.</p>}
        {os === 'unraid' && <p><b>Apps</b> → search <b>Chirp-Bridge</b> → Install → Apply.</p>}
        {os === 'ha' && <p><a className="underline text-chirp-300" href={installCommands.homeAssistant} target="_blank" rel="noopener noreferrer">Add the Chirp repository to Home Assistant</a>, then install <b>Chirp Network Bridge</b>. Needs Home Assistant OS. It's a preview.</p>}
        <p className="text-xs text-gray-500">One bridge handles many cameras. Already running one for a single camera? Update it; the page comes with the new version.</p>
      </Step>
      <Step n={2} title="Open its page">
        <p>Go to <code className="text-chirp-300">http://that-computer:8095</code> and set a password for the page.</p>
      </Step>
      <Step n={3} title="Pair it with Chirp" done={!!paired}>
        {!made ? (
          <div className="flex gap-2">
            <input className="input flex-1" value={name} onChange={e => setName(e.target.value)} aria-label="Bridge name" maxLength={60}/>
            <button className="btn-primary flex items-center gap-1.5" onClick={make} disabled={busy}>
              {busy ? <Loader2 size={13} className="animate-spin"/> : null} Make pairing code</button>
          </div>
        ) : paired ? (
          <p className="text-chirp-300 flex items-center gap-1.5"><CheckCircle2 size={14}/> <b>{paired.name}</b> is paired.</p>
        ) : left > 0 ? (
          <div className="space-y-2">
            <p>On the bridge page, paste:</p>
            <p className="text-xs text-gray-500">Chirp address</p><Copyable text={made.server} what="server"/>
            <p className="text-xs text-gray-500">Pairing code (works once, {Math.floor(left / 60)}:{String(left % 60).padStart(2, '0')} left)</p>
            <Copyable text={made.code} what="code" mono={false}/>
            <p className="text-xs text-gray-500 flex items-center gap-1.5"><Loader2 size={12} className="animate-spin"/> Waiting for the bridge…</p>
          </div>
        ) : (
          <div className="flex items-center gap-3"><p className="text-amber-300">That code expired.</p>
            <button className="btn-secondary" onClick={make}>Make a new one</button></div>
        )}
        {error && <p className="text-red-400 text-xs">{error}</p>}
      </Step>
      <Step n={4} title="Add cameras on the bridge page">
        <p>Name each camera and paste its stream address; <b>Test address</b> checks that sound comes through. Each one shows up here under Cameras.
          Addresses and camera passwords stay on the bridge.</p>
      </Step>
    </ol>
  )
}

export default function AddStation({ onClose, onAdded }) {
  const [kind, setKind] = useState('pi')
  const [name, setName] = useState('')
  const [made, setMade] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [copied, setCopied] = useState(false)
  const [progress, setProgress] = useState({ fetched: false, device: null })
  const startCount = useRef(null)

  const make = async () => {
    setBusy(true); setError(null)
    try {
      const origin = /^https?:$/.test(window.location.protocol) ? window.location.origin : undefined
      const devs = await api.devices.list().catch(() => [])
      startCount.current = new Set(devs.map(d => d.id))
      setMade(await api.devices.setupCode(name.trim() || 'Station', origin))
      hapticEvent('success')
    } catch (e) { setError(e.message) } finally { setBusy(false) }
  }

  // Follow the station: the key shows when the Pi fetched the script; a new
  // device in the list means it checked in.
  useEffect(() => {
    if (!made) return
    let stop = false
    const tick = async () => {
      try {
        const [keys, devs] = await Promise.all([api.settings.deviceKeys.list(), api.devices.list()])
        if (stop) return
        const k = keys.find(x => x.id === made.key_id)
        const fresh = devs.find(d => !startCount.current?.has(d.id))
        setProgress({ fetched: !!k?.setup_fetched_at, device: fresh || null })
        if (fresh) { hapticEvent('success'); onAdded?.(); return }
      } catch { /* keep polling */ }
      if (!stop) setTimeout(tick, 8000)
    }
    const t = setTimeout(tick, 4000)
    return () => { stop = true; clearTimeout(t) }
  }, [made])

  const copy = async () => {
    try { await navigator.clipboard.writeText(made.command); setCopied(true); hapticEvent('success'); setTimeout(() => setCopied(false), 1800) } catch { /* no clipboard */ }
  }
  const expires = made ? new Date(made.expires_at).toLocaleString(undefined, { weekday: 'short', hour: 'numeric', minute: '2-digit' }) : ''

  return createPortal(
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center sm:p-4 bg-black/70"
         onClick={e => e.target === e.currentTarget && onClose()} role="dialog" aria-modal="true" aria-label="Add a station">
      <div className="bg-surface-800 border border-surface-600 rounded-t-2xl sm:rounded-2xl w-full max-w-lg max-h-[92vh] overflow-y-auto"
           style={{ paddingBottom: 'env(safe-area-inset-bottom)' }}>
        <div className="flex items-center justify-between p-5 border-b border-surface-700">
          <h2 className="font-semibold text-white flex items-center gap-2"><Radio size={16} className="text-chirp-500"/> Add a station</h2>
          <button onClick={onClose} aria-label="Close" className="text-gray-500 hover:text-gray-200"><X size={18}/></button>
        </div>
        <div className="px-5 pt-4 flex gap-1.5" role="tablist">
          {[['pi', 'Raspberry Pi station', Radio], ['camera', 'Camera or network mic', Camera]].map(([k, label, Icon]) => (
            <button key={k} role="tab" aria-selected={kind === k} onClick={() => setKind(k)}
                    className={`flex-1 flex items-center justify-center gap-1.5 rounded-lg px-3 py-2 text-xs font-medium ${kind === k ? 'bg-chirp-700/40 text-chirp-200' : 'text-gray-400 hover:text-gray-200'}`}>
              <Icon size={13}/> {label}
            </button>
          ))}
        </div>
        {kind === 'camera' ? <>
          <BridgeSetup onAdded={onAdded}/>
          <details className="px-5 pb-5 text-sm text-gray-400">
            <summary className="cursor-pointer text-gray-300">Advanced: one camera without the bridge page</summary>
            <CameraSetup onAdded={onAdded}/>
          </details>
        </> : <ol className="p-5 space-y-5">
          <Step n={1} title="Get the parts">
            <ul className="list-disc pl-4 space-y-0.5">{PARTS.map(p => <li key={p}>{p}</li>)}</ul>
          </Step>
          <Step n={2} title="Set up the Pi">
            <p>
              Flash <b className="text-gray-300">Raspberry Pi OS (64-bit)</b> with{' '}
              <a href="https://www.raspberrypi.com/software/" target="_blank" rel="noopener noreferrer" className="text-chirp-400 underline">Raspberry Pi Imager</a>.
              In its settings, set Wi-Fi, a username and password, and turn on SSH. Plug in the microphone and power it on.
            </p>
            <p>From your computer: <code className="text-chirp-400">ssh YOUR-USERNAME@raspberrypi.local</code></p>
          </Step>
          <Step n={3} title="Run one command on the Pi" done={progress.fetched}>
            {!made ? (
              <div className="space-y-2">
                <label className="block text-xs text-gray-500" htmlFor="station-name">Station name</label>
                <div className="flex gap-2">
                  <input id="station-name" className="input flex-1" placeholder="Garden Pi" maxLength={60}
                         value={name} onChange={e => setName(e.target.value)} onKeyDown={e => e.key === 'Enter' && make()}/>
                  <button className="btn-primary flex items-center gap-1.5" onClick={make} disabled={busy}>
                    {busy ? <Loader2 size={14} className="animate-spin"/> : <Terminal size={14}/>} Make command
                  </button>
                </div>
              </div>
            ) : (
              <div className="space-y-2">
                <div className="flex gap-2 items-stretch">
                  <code className="flex-1 min-w-0 rounded-lg bg-surface-900 border border-surface-600 px-3 py-2 text-xs text-chirp-300 break-all select-all">{made.command}</code>
                  <button className="btn-secondary flex items-center gap-1.5 flex-shrink-0" onClick={copy}>
                    {copied ? <><Check size={13}/> Copied</> : <><Copy size={13}/> Copy</>}
                  </button>
                </div>
                <p className="text-xs text-gray-500">
                  Downloads, installs (10–20 minutes) and connects the station as <b className="text-gray-400">{made.name}</b>. Works until {expires}; keep it private, it carries the station's key.
                </p>
              </div>
            )}
          </Step>
          <Step n={4} title="Wait for it to check in" done={!!progress.device}>
            {!made ? <p>The station appears here and in Devices when it's running.</p>
              : progress.device ? (
                <p className="flex items-center gap-2 text-chirp-300"><CheckCircle2 size={15}/> {progress.device.name || made.name} is connected.</p>
              ) : progress.fetched ? (
                <p className="flex items-center gap-2"><Loader2 size={14} className="animate-spin"/> The Pi has the setup script and is installing…</p>
              ) : (
                <p className="flex items-center gap-2"><Loader2 size={14} className="animate-spin"/> Waiting for the Pi to run the command…</p>
              )}
          </Step>
        </ol>}
        {error && <p className="px-5 pb-3 text-sm text-red-400">{error}</p>}
        <div className="px-5 pb-5 flex items-center justify-between gap-3">
          <a href={kind === 'camera' ? '/setup.html#cameras' : '/setup.html'} target="_blank" rel="noopener" className="text-xs text-gray-400 hover:text-gray-200 flex items-center gap-1">
            Full guide, microphones and troubleshooting <ExternalLink size={11}/>
          </a>
          <button className={progress.device ? 'btn-primary' : 'btn-secondary'} onClick={onClose}>{progress.device ? 'Done' : 'Close'}</button>
        </div>
      </div>
    </div>,
    document.body
  )
}
