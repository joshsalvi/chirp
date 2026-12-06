import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { Share2, X, Copy, Check, ExternalLink, Link2, Clock, Eye, Trash2 } from 'lucide-react'
import { api } from '../lib/api'
import { isNative } from '../native'
import { hapticEvent } from '../lib/haptics'

// Share links: each one is a public page (/s/<token>) anyone can open
// without an account, with its own expiry, picked when it's made.

export const EXPIRY_CHOICES = [
  { days: 1, label: '1 day' },
  { days: 7, label: '1 week' },
  { days: 30, label: '30 days' },
  { days: 90, label: '90 days' },
  { days: 365, label: '1 year' },
  { days: 0, label: 'Never' },
]

const fullUrl = (path) => new URL(path, window.location.origin).href

export function expiryText(iso) {
  if (!iso) return "Doesn't expire"
  const d = new Date(iso)
  const days = Math.ceil((d - Date.now()) / 864e5)
  if (days <= 0) return 'Expired'
  const date = d.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: d.getFullYear() !== new Date().getFullYear() ? 'numeric' : undefined })
  return days === 1 ? 'Expires tomorrow' : days <= 14 ? `Expires in ${days} days` : `Expires ${date}`
}

async function shareOut(url, title) {
  try {
    if (isNative() && window.Capacitor?.isPluginAvailable?.('Share')) {
      const { Share } = await import('@capacitor/share')
      await Share.share({ title, url })
      return true
    }
    if (navigator.share) { await navigator.share({ title, url }); return true }
  } catch { /* cancelled */ }
  return false
}

function CopyButton({ text }) {
  const [done, setDone] = useState(false)
  return (
    <button type="button" className="btn-secondary flex items-center gap-1.5 flex-shrink-0"
            onClick={async () => {
              try { await navigator.clipboard.writeText(text); hapticEvent('success'); setDone(true); setTimeout(() => setDone(false), 1800) } catch { /* no clipboard */ }
            }}>
      {done ? <><Check size={13}/> Copied</> : <><Copy size={13}/> Copy</>}
    </button>
  )
}

export function ShareDialog({ recording, onClose }) {
  const [info, setInfo] = useState(null)          // {shares, enabled, default_days}
  const [days, setDays] = useState(null)
  const [made, setMade] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  const load = () => api.recordings.shares(recording.id).then(d => {
    setInfo(d)
    setDays(v => v ?? d.default_days ?? 30)
  }).catch(e => setError(e.message))
  useEffect(() => { load() }, [recording.id])

  const make = async () => {
    setBusy(true); setError(null)
    try {
      const s = await api.recordings.share(recording.id, days || null)
      setMade(s); hapticEvent('success'); load()
    } catch (e) { setError(e.message) } finally { setBusy(false) }
  }
  const revoke = async (token) => {
    try { await api.shares.revoke(token); if (made?.token === token) setMade(null); load() } catch (e) { setError(e.message) }
  }

  const title = recording.top_species || 'A recording'
  const others = (info?.shares || []).filter(s => s.token !== made?.token)
  return createPortal(
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center sm:p-4 bg-black/70"
         onClick={e => e.target === e.currentTarget && onClose()} role="dialog" aria-modal="true" aria-label="Share recording">
      <div className="bg-surface-800 border border-surface-600 rounded-t-2xl sm:rounded-2xl w-full max-w-md max-h-[90vh] overflow-y-auto"
           style={{ paddingBottom: 'env(safe-area-inset-bottom)' }}>
        <div className="flex items-center justify-between p-5 border-b border-surface-700">
          <h2 className="font-semibold text-white flex items-center gap-2">
            <Share2 size={15} className="text-chirp-500"/> Share recording
          </h2>
          <button onClick={onClose} aria-label="Close" className="text-gray-500 hover:text-gray-200"><X size={18}/></button>
        </div>
        <div className="p-5 space-y-5">
          {info && info.enabled === false ? (
            <p className="text-sm text-gray-400">Sharing links is turned off for this site. An admin can turn it on in Settings → Shared Links.</p>
          ) : made ? (
            <div className="space-y-3">
              <p className="text-sm text-gray-300">Anyone with this link can listen, without an account. {expiryText(made.expires_at)}.</p>
              <div className="flex gap-2">
                <input className="input flex-1 font-mono text-xs" readOnly value={fullUrl(made.url)} onFocus={e => e.target.select()}/>
                <CopyButton text={fullUrl(made.url)}/>
              </div>
              <div className="flex gap-2">
                <button type="button" className="btn-primary flex-1 flex items-center justify-center gap-1.5"
                        onClick={async () => { if (!(await shareOut(fullUrl(made.url), title))) navigator.clipboard?.writeText(fullUrl(made.url)) }}>
                  <Share2 size={14}/> Send link
                </button>
                <a className="btn-secondary flex items-center gap-1.5" href={made.url} target="_blank" rel="noopener noreferrer">
                  <ExternalLink size={14}/> Open
                </a>
              </div>
              <button type="button" className="text-xs text-gray-400 underline" onClick={() => setMade(null)}>Make another link</button>
            </div>
          ) : (
            <div className="space-y-3">
              <p className="text-sm text-gray-400">
                Makes a public page with the sound, its spectrogram and the birds heard. It doesn't show your location or site name.
              </p>
              <div>
                <p className="text-xs font-medium text-gray-400 mb-2 flex items-center gap-1.5"><Clock size={12}/> Link works for</p>
                <div className="grid grid-cols-3 gap-2" role="radiogroup" aria-label="Link expiry">
                  {EXPIRY_CHOICES.map(c => (
                    <button key={c.days} type="button" role="radio" aria-checked={days === c.days}
                            onClick={() => setDays(c.days)}
                            className={`rounded-lg px-2 py-2 text-sm border transition-colors ${days === c.days
                              ? 'border-chirp-500 bg-chirp-500/15 text-white' : 'border-surface-600 text-gray-300 hover:border-surface-500'}`}>
                      {c.label}{c.days === info?.default_days ? <span className="block text-[10px] text-gray-500">default</span> : null}
                    </button>
                  ))}
                </div>
              </div>
              <button type="button" className="btn-primary w-full flex items-center justify-center gap-1.5"
                      onClick={make} disabled={busy || !info}>
                <Link2 size={14}/> {busy ? 'Making link…' : 'Make link'}
              </button>
            </div>
          )}
          {error && <p className="text-sm text-red-400">{error}</p>}
          {others.length > 0 && (
            <div>
              <p className="text-xs font-medium text-gray-400 mb-2">Links already shared</p>
              <ul className="space-y-2">
                {others.map(s => (
                  <li key={s.token} className="flex items-center gap-2 text-sm">
                    <span className="flex-1 min-w-0">
                      <span className="block text-gray-200 truncate font-mono text-xs">{fullUrl(s.url)}</span>
                      <span className="text-xs text-gray-500">{expiryText(s.expires_at)} · {s.views} view{s.views === 1 ? '' : 's'}</span>
                    </span>
                    <CopyButton text={fullUrl(s.url)}/>
                    <button type="button" aria-label="Stop sharing this link" title="Stop sharing"
                            className="p-2 text-gray-500 hover:text-red-400" onClick={() => revoke(s.token)}><Trash2 size={15}/></button>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </div>
    </div>,
    document.body
  )
}

// Settings → Shared Links: your live links (every link, for admins), and
// for admins whether members may share and how long new links last.
export function SharedLinksSettings({ isAdmin }) {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [saved, setSaved] = useState(false)
  const load = () => api.shares.list().then(setData).catch(e => setError(e.message))
  useEffect(() => { load() }, [])

  const save = async (patch) => {
    setData(d => ({ ...d, ...(patch.public_shares_enabled !== undefined ? { enabled: patch.public_shares_enabled } : {}),
                         ...(patch.share_default_days !== undefined ? { default_days: patch.share_default_days } : {}) }))
    try { await api.settings.update(patch); setSaved(true); setTimeout(() => setSaved(false), 1500) } catch (e) { setError(e.message); load() }
  }
  const revoke = async (token) => { try { await api.shares.revoke(token); load() } catch (e) { setError(e.message) } }

  if (!data) return error ? <p className="text-sm text-red-400">{error}</p> : <div className="h-20 animate-pulse rounded bg-surface-700/40"/>
  return (
    <div className="space-y-5">
      {isAdmin && (
        <div className="space-y-4">
          <label className="flex items-start justify-between gap-4 cursor-pointer">
            <span>
              <span className="block text-sm font-medium text-gray-200">Allow share links</span>
              <span className="block text-xs text-gray-500 mt-1">Members can make public links to recordings. Off: no new links, and existing ones stop working.</span>
            </span>
            <input type="checkbox" className="w-4 h-4 accent-chirp-500 flex-shrink-0 mt-0.5" checked={data.enabled}
                   onChange={e => save({ public_shares_enabled: e.target.checked })}/>
          </label>
          <div>
            <p className="text-sm font-medium text-gray-200">New links last</p>
            <p className="text-xs text-gray-500 mt-1 mb-2">The choice already picked when someone shares. They can change it each time.</p>
            <select className="input max-w-[12rem]" value={data.default_days}
                    onChange={e => save({ share_default_days: Number(e.target.value) })}>
              {EXPIRY_CHOICES.map(c => <option key={c.days} value={c.days}>{c.label}</option>)}
            </select>
            {saved && <span className="ml-3 text-xs text-chirp-400">Saved</span>}
          </div>
        </div>
      )}
      <div>
        <p className="text-sm font-medium text-gray-200 mb-2">{isAdmin ? 'Live links at this site' : 'Your live links'}</p>
        {data.shares.length === 0 ? (
          <p className="text-sm text-gray-500">No links shared yet. Open a recording and tap Share to make one.</p>
        ) : (
          <ul className="divide-y divide-surface-700">
            {data.shares.map(s => (
              <li key={s.token} className="py-2.5 flex items-center gap-3">
                <span className="flex-1 min-w-0">
                  <a href={`/recordings/${s.recording_id}`} className="block text-sm text-gray-200 hover:text-chirp-400 truncate">
                    {s.title || 'Recording'}{s.recorded_at ? <span className="text-gray-500"> · {new Date(s.recorded_at).toLocaleDateString()}</span> : null}
                  </a>
                  <span className="text-xs text-gray-500 flex flex-wrap gap-x-3">
                    <span><Clock size={11} className="inline -mt-0.5"/> {expiryText(s.expires_at)}</span>
                    <span><Eye size={11} className="inline -mt-0.5"/> {s.views} view{s.views === 1 ? '' : 's'}</span>
                    {isAdmin && s.created_by ? <span>by {s.created_by}</span> : null}
                  </span>
                </span>
                <CopyButton text={fullUrl(s.url)}/>
                <button type="button" aria-label="Stop sharing this link" title="Stop sharing"
                        className="p-2 text-gray-500 hover:text-red-400" onClick={() => revoke(s.token)}><Trash2 size={15}/></button>
              </li>
            ))}
          </ul>
        )}
        {error && <p className="text-sm text-red-400 mt-2">{error}</p>}
      </div>
    </div>
  )
}
