import { useEffect, useState } from 'react'
import { Radio, Copy, Check, Loader2, Languages, RefreshCw, Trash2 } from 'lucide-react'
import { api } from '../lib/api'
import { deviceBirdLang, setDeviceBirdLang } from '../lib/birdNames'

// Two self-saving Settings panels: bird-name language, and the outputs other
// tools read (MQTT + Home Assistant, detection log, OBS overlay, Prometheus).
// They save only their own keys, like the Near Misses panel.

function useSettings() {
  const [s, setS] = useState(null)
  useEffect(() => { api.settings.get().then(setS).catch(() => {}) }, [])
  return [s, setS]
}

function CopyLine({ text }) {
  const [ok, setOk] = useState(false)
  return (
    <div className="flex gap-2 items-start">
      <code className="flex-1 min-w-0 rounded-lg bg-surface-900 border border-surface-600 px-3 py-2 text-[11px] text-chirp-300 break-all select-all">{text}</code>
      <button className="btn-secondary flex items-center gap-1.5 flex-shrink-0" onClick={async () => { try { await navigator.clipboard.writeText(text); setOk(true); setTimeout(() => setOk(false), 1500) } catch { /* no clipboard */ } }}>
        {ok ? <><Check size={13}/> Copied</> : <><Copy size={13}/> Copy</>}</button>
    </div>
  )
}

// Full languages first, then partial ones with how many species they name.
function LangOptions({ langs, english }) {
  const full = langs.filter(l => l.full !== false), part = langs.filter(l => l.full === false)
  return (
    <>
      {english && <option value="">English</option>}
      <optgroup label="Full">{full.map(l => <option key={l.code || 'en'} value={l.code}>{l.name}</option>)}</optgroup>
      {part.length > 0 && (
        <optgroup label="Partial (mostly local birds)">
          {part.map(l => <option key={l.code} value={l.code}>{l.name} · {l.species?.toLocaleString()} species</option>)}
        </optgroup>
      )}
    </>
  )
}

export function BirdNamesSettings({ isAdmin }) {
  const [s, setS] = useSettings()
  const [langs, setLangs] = useState([])
  const [device, setDevice] = useState(deviceBirdLang())
  const [msg, setMsg] = useState(null)
  useEffect(() => { api.species.languages().then(setLangs).catch(() => {}) }, [])
  const saveSite = async (v) => {
    setMsg(null)
    try {
      const out = await api.settings.update({ species_language: v || '' })
      setS(out); window.dispatchEvent(new Event('chirp-settings-saved'))
      if (v) { setMsg('Loading names…'); await api.species.names(v); setMsg('Saved.') } else setMsg('Saved.')
    } catch (e) { setMsg(e.message) }
  }
  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2 text-sm text-gray-300"><Languages size={14}/> Bird names</div>
      <p className="text-xs text-gray-500">Common names from eBird. {langs.filter(l => l.code && l.full).length || 24} languages name nearly every species; the partial ones mostly cover their own region’s birds, and the rest stay in English. English names stay in tooltips, searches and exports.</p>
      {isAdmin && (
        <label className="block text-xs text-gray-400">For everyone on this site
          <select className="input w-full mt-1" value={s?.species_language || ''} onChange={e => saveSite(e.target.value)}>
            <LangOptions langs={langs}/>
          </select>
        </label>
      )}
      <label className="block text-xs text-gray-400">On this device
        <select className="input w-full mt-1" value={device === null ? '__site' : device}
                onChange={e => { const v = e.target.value === '__site' ? null : e.target.value; setDevice(v); setDeviceBirdLang(v) }}>
          <option value="__site">Same as the site</option>
          <LangOptions langs={langs.filter(l => l.code)} english/>
        </select>
      </label>
      {msg && <p className="text-xs text-gray-500">{msg}</p>}
    </div>
  )
}

export function OutputsSettings() {
  const [s, setS] = useSettings()
  const [f, setF] = useState(null)
  const [busy, setBusy] = useState('')
  const [msg, setMsg] = useState({})
  const [overlay, setOverlay] = useState(null)
  const [metrics, setMetrics] = useState(null)
  const [log, setLog] = useState(null)
  useEffect(() => {
    if (!s || f) return
    setF({ mqtt_enabled: !!s.mqtt_enabled, mqtt_host: s.mqtt_host || '', mqtt_port: s.mqtt_port || 1883, mqtt_username: s.mqtt_username || '',
           mqtt_password: s.mqtt_password || '', mqtt_tls: !!s.mqtt_tls, mqtt_topic: s.mqtt_topic || 'chirp',
           mqtt_ha_discovery: s.mqtt_ha_discovery !== false, detection_log_enabled: !!s.detection_log_enabled })
  }, [s, f])
  if (!f) return null
  const set = k => e => setF(x => ({ ...x, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value }))
  const note = (k, ok, text) => setMsg(m => ({ ...m, [k]: { ok, text } }))
  const save = async (extra = {}) => {
    const body = { ...f, mqtt_port: parseInt(f.mqtt_port, 10) || 1883, ...extra }
    if (!body.mqtt_password || body.mqtt_password.includes('*')) delete body.mqtt_password
    const out = await api.settings.update(body)
    setS(out)
    return out
  }
  const run = async (k, fn) => { setBusy(k); try { await fn() } catch (e) { note(k, false, e.message) } setBusy('') }
  const Btn = ({ k, onClick, children, kind = 'btn-secondary' }) => (
    <button className={`${kind} flex items-center gap-1.5`} onClick={() => run(k, onClick)} disabled={!!busy}>
      {busy === k ? <Loader2 size={13} className="animate-spin"/> : null}{children}</button>
  )
  const Msg = ({ k }) => msg[k] ? <p className={`text-xs ${msg[k].ok ? 'text-chirp-300' : 'text-red-400'}`}>{msg[k].text}</p> : null

  return (
    <div className="space-y-6">
      <div className="space-y-3">
        <label className="flex items-center gap-2 text-sm text-gray-200"><input type="checkbox" checked={f.mqtt_enabled} onChange={set('mqtt_enabled')}/> MQTT</label>
        <p className="text-xs text-gray-500">Publishes each detection to your broker, with retained <code>last</code> and <code>today</code> topics. With Home Assistant discovery on, a Chirp device with Last bird, confidence, species today and detections today appears in Home Assistant by itself.</p>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
          <input className="input sm:col-span-2" placeholder="Broker address, e.g. 192.168.1.20" value={f.mqtt_host} onChange={set('mqtt_host')} aria-label="MQTT broker address"/>
          <input className="input" placeholder="Port" value={f.mqtt_port} onChange={set('mqtt_port')} inputMode="numeric" aria-label="MQTT port"/>
          <input className="input" placeholder="User (optional)" value={f.mqtt_username} onChange={set('mqtt_username')} autoComplete="off" aria-label="MQTT user"/>
          <input className="input" placeholder="Password" type="password" value={f.mqtt_password} onChange={set('mqtt_password')} autoComplete="new-password" aria-label="MQTT password"/>
          <input className="input" placeholder="Topic" value={f.mqtt_topic} onChange={set('mqtt_topic')} aria-label="MQTT topic prefix"/>
        </div>
        <div className="flex flex-wrap gap-4 text-xs text-gray-400">
          <label className="flex items-center gap-1.5"><input type="checkbox" checked={f.mqtt_ha_discovery} onChange={set('mqtt_ha_discovery')}/> Home Assistant discovery</label>
          <label className="flex items-center gap-1.5"><input type="checkbox" checked={f.mqtt_tls} onChange={set('mqtt_tls')}/> TLS</label>
        </div>
        <div className="flex flex-wrap gap-2">
          <Btn k="mqtt" kind="btn-primary" onClick={async () => { await save(); note('mqtt', true, 'Saved.') }}>Save</Btn>
          <Btn k="mqttTest" onClick={async () => { await save(); const r = await api.outputs.mqttTest(); note('mqttTest', true, `Sent a test bird to ${r.topic}${r.discovery ? ' and the Home Assistant sensors' : ''}.`) }}><Radio size={13}/> Send a test</Btn>
        </div>
        <Msg k="mqtt"/><Msg k="mqttTest"/>
      </div>

      <div className="space-y-3">
        <label className="flex items-center gap-2 text-sm text-gray-200"><input type="checkbox" checked={f.detection_log_enabled}
          onChange={e => { const v = e.target.checked; setF(x => ({ ...x, detection_log_enabled: v })); run('log', async () => { await save({ detection_log_enabled: v }); note('log', true, v ? 'Logging new detections.' : 'Log off.') }) }}/> Detection log</label>
        <p className="text-xs text-gray-500">One line per detection (time, name, scientific name, confidence, station) in <code>data/logs</code>. An OBS text source can read it, or <code>tail -f</code>.</p>
        <Btn k="logView" onClick={async () => setLog((await api.outputs.detectionLog(30)).lines)}><RefreshCw size={13}/> Show the last lines</Btn>
        {log && <pre className="rounded-lg bg-surface-900 border border-surface-700 p-2 text-[11px] text-gray-400 max-h-48 overflow-auto whitespace-pre-wrap">{log.length ? log.join('\n') : 'Nothing logged yet.'}</pre>}
        <Msg k="log"/>
      </div>

      <div className="space-y-3">
        <div className="text-sm text-gray-200">OBS overlay</div>
        <p className="text-xs text-gray-500">A transparent page with the latest birds for a feeder stream. In OBS add a Browser source with this link. Add <code>?theme=light</code>, <code>&amp;n=1</code>, <code>&amp;photo=0</code>, <code>&amp;corner=tr</code> or <code>&amp;fade=10</code> (minutes) to change it.</p>
        {overlay ? <CopyLine text={overlay}/> : s?.overlay_token_set ? <p className="text-xs text-gray-500">A link is on. Make a new one to see it again.</p> : null}
        <div className="flex flex-wrap gap-2">
          <Btn k="ov" onClick={async () => setOverlay((await api.outputs.overlayToken()).url)}>{overlay ? 'New link' : 'Make link'}</Btn>
          {overlay && <Btn k="ovOff" onClick={async () => { await api.outputs.overlayOff(); setOverlay(null); note('ov', true, 'Overlay link turned off.') }}><Trash2 size={13}/> Turn off</Btn>}
        </div>
        <Msg k="ov"/>
      </div>

      <div className="space-y-3">
        <div className="text-sm text-gray-200">Prometheus and Grafana</div>
        <p className="text-xs text-gray-500">Detections, species, station check-ins and server memory for Prometheus. Use the link as the scrape target (its path holds the key), or give it to the chirp-grafana image, which comes with a Chirp dashboard.</p>
        {metrics && <CopyLine text={metrics}/>}
        <div className="flex flex-wrap gap-2">
          <Btn k="mt" onClick={async () => setMetrics((await api.outputs.metricsToken()).url)}>{metrics ? 'New link' : 'Make link'}</Btn>
          {metrics && <Btn k="mtOff" onClick={async () => { await api.outputs.metricsOff(); setMetrics(null); note('mt', true, 'Metrics link turned off.') }}><Trash2 size={13}/> Turn off</Btn>}
        </div>
        <Msg k="mt"/>
      </div>
    </div>
  )
}
