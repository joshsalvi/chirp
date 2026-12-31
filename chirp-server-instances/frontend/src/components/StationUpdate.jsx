import { useState } from 'react'
import { ArrowUpCircle, CheckCircle2, ChevronDown, ChevronUp, Loader2, AlertCircle } from 'lucide-react'
import { api } from '../lib/api'
import { Command } from './PiSetup'

const DOING = { downloading: 'Downloading', installing: 'Installing', restarting: 'Restarting on', trying: 'Checking' }
const origin = () => /^https?:$/.test(window.location.protocol) ? window.location.origin : undefined

// The software row on a station's card: what it runs, updating, auto-update
// and going back. info is one entry of GET /stations/updates.
export default function StationUpdate({ device, info, versions, isAdmin, onChanged }) {
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState(null)
  const [error, setError] = useState(null)
  const [command, setCommand] = useState(null)
  const [older, setOlder] = useState('')
  if (!info) return null
  const st = info.status
  const doing = st && DOING[st.state]
  const wrong = st && (st.state === 'failed' || st.state === 'rolled_back')
  const newest = versions?.find(v => v.version === info.latest)

  const install = async (version) => {
    setBusy(true); setError(null); setMessage(null)
    try { setMessage((await api.stations.update(device.id, version, origin())).message); onChanged?.() }
    catch (e) {
      setError(e.message)
      if (!info.self_updating) try { setCommand(await api.stations.updateCommand(device.id, origin())) } catch { /* the message says enough */ }
    } finally { setBusy(false) }
  }
  const goBack = () => {
    if (window.confirm(`Put ${device.name} back on ${older}?\n\nIt restarts, which takes about a minute. Automatic updates turn off so it stays there.`)) install(older)
  }
  const auto = async (enabled) => {
    setError(null)
    try { await api.stations.autoUpdate(device.id, enabled); onChanged?.() } catch (e) { setError(e.message) }
  }
  return (
    <div className="mx-4 mb-3 rounded-lg border border-surface-700 text-xs">
      <div className="px-3 py-2 flex items-center gap-2 flex-wrap">
        {doing || info.waiting_for ? <Loader2 size={13} className="animate-spin text-chirp-400"/>
          : wrong ? <AlertCircle size={13} className="text-amber-300"/>
          : info.available ? <ArrowUpCircle size={13} className="text-chirp-400"/> : <CheckCircle2 size={13} className="text-gray-500"/>}
        <span className="flex-1 min-w-0" style={{ color: 'var(--text-secondary)' }}>
          {doing ? `${doing} ${st.to}…`
            : info.waiting_for ? `${info.waiting_for} installs at the next check-in…`
            : wrong ? `${st.to} didn't work out, so it's on ${info.current}.`
            : info.available ? `Software ${info.current}. ${info.latest} is available.` : `Software ${info.current}, up to date.`}
        </span>
        {isAdmin && info.available && !doing && !info.waiting_for && (
          <button className="btn-primary text-xs px-3 py-1.5" onClick={() => install(info.latest)} disabled={busy}>
            {busy ? 'Sending…' : wrong && st.to === info.latest ? 'Try again' : `Update to ${info.latest}`}</button>
        )}
        <button className="p-1 text-gray-500 hover:text-gray-300" onClick={() => setOpen(o => !o)} aria-expanded={open} aria-label="Software details">
          {open ? <ChevronUp size={14}/> : <ChevronDown size={14}/>}</button>
      </div>
      {(message || error || command) && (
        <div className="px-3 pb-2 space-y-2" aria-live="polite">
          {error ? <p className="text-amber-300">{error}</p> : <p className="text-chirp-300">{message}</p>}
          {command && <Command text={command.command} expires={command.expires_at}/>}
        </div>
      )}
      {open && (
        <div className="px-3 pb-3 pt-2 space-y-3 border-t border-surface-700" style={{ color: 'var(--text-secondary)' }}>
          {wrong && st.error && <p>{st.error}</p>}
          {newest && (
            <div>
              <p className="font-medium text-gray-300">{info.available ? 'New in' : 'In'} {newest.version}{newest.title ? `: ${newest.title}` : ''}</p>
              <ul className="list-disc pl-4 mt-1 space-y-0.5">{(newest.notes || []).map(n => <li key={n}>{n}</li>)}</ul>
            </div>
          )}
          {isAdmin && info.self_updating && (
            <label className="flex items-start gap-2 cursor-pointer">
              <input type="checkbox" className="mt-0.5 accent-[var(--accent-500)]" checked={info.auto} onChange={e => auto(e.target.checked)}/>
              <span><span className="text-gray-300">Update by itself.</span> New versions install between noon and 4 PM, when birds are quietest. If one doesn't start, the station puts the old one back.</span>
            </label>
          )}
          {isAdmin && info.older.length > 0 && (
            <div className="flex items-center gap-2 flex-wrap">
              <label htmlFor={`older-${device.id}`}>Go back to</label>
              <select id={`older-${device.id}`} className="input text-xs py-1 w-auto" value={older} onChange={e => setOlder(e.target.value)}>
                <option value="">Pick a version</option>
                {info.older.map(v => <option key={v} value={v}>{v}</option>)}
              </select>
              <button className="btn-secondary text-xs px-3 py-1.5" disabled={!older || busy} onClick={goBack}>Go back</button>
            </div>
          )}
          {isAdmin && info.self_updating && !info.older.length && <p className="text-gray-500">Earlier versions show up here after the first update, in case you want to go back.</p>}
        </div>
      )}
    </div>
  )
}
