import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { X, Copy, Check, Radio, Terminal, Loader2, CheckCircle2, ExternalLink } from 'lucide-react'
import { api } from '../lib/api'
import { hapticEvent } from '../lib/haptics'

// Add a station: one name, one command to paste on the Pi. The dialog then
// follows along: script downloaded → installing → station checked in.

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

export default function AddStation({ onClose, onAdded }) {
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
        <ol className="p-5 space-y-5">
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
        </ol>
        {error && <p className="px-5 pb-3 text-sm text-red-400">{error}</p>}
        <div className="px-5 pb-5 flex items-center justify-between gap-3">
          <a href="/setup.html" target="_blank" rel="noopener" className="text-xs text-gray-400 hover:text-gray-200 flex items-center gap-1">
            Full guide, microphones and troubleshooting <ExternalLink size={11}/>
          </a>
          <button className={progress.device ? 'btn-primary' : 'btn-secondary'} onClick={onClose}>{progress.device ? 'Done' : 'Close'}</button>
        </div>
      </div>
    </div>,
    document.body
  )
}
