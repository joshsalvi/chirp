import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { Inbox, Search, Paperclip, Send, ArrowLeft, CheckCircle2, RotateCcw, Trash2, Download, Loader2, FileText, X, ExternalLink } from 'lucide-react'
import { api } from '../lib/api'

// Global Admin → Support: every conversation from ourchirp.com and from
// self-hosted servers (they relay here). Inbox on the left, the conversation
// on the right; on a phone, one at a time.
const muted = { color: 'var(--text-tertiary)' }
const KIND = { question: 'Question', problem: 'Problem', feature: 'Feature idea', testflight: 'TestFlight', nest: 'Chirp Nest', other: 'Other' }
const STATUS = [['open', 'Open'], ['done', 'Done'], ['deleted', 'Deleted'], ['all', 'All']]
const when = (t) => {
  const d = new Date(t), now = new Date()
  return d.toDateString() === now.toDateString() ? d.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })
    : d.toLocaleDateString([], { month: 'short', day: 'numeric' })
}
const pill = (on) => on ? { background: 'var(--nav-active-bg)', color: 'var(--accent-400)' } : { background: 'var(--bg-raised)', color: 'var(--text-tertiary)' }

// The tab: counts and a link to the inbox.
export function SupportSummaryCard() {
  const [s, setS] = useState(null)
  const [error, setError] = useState(null)
  useEffect(() => { api.admin.supportStats().then(setS).catch(e => setError(e.message)) }, [])
  if (error) return <p className="text-sm" style={{ color: 'var(--pastel-red)' }}>{error}</p>
  if (!s) return <div className="skeleton h-24 rounded-xl"/>
  const kinds = Object.keys(s.support)
  const reqKinds = Object.keys(s.requests)
  return (
    <div className="card p-4 space-y-3">
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-sm font-semibold" style={{ color: 'var(--text-primary)' }}><Inbox size={15}/> Support</div>
        <Link to="/admin/support" className="btn-primary text-xs px-3 py-1.5 flex items-center gap-1.5">Open support inbox <ExternalLink size={12}/></Link>
      </div>
      <div className="grid grid-cols-3 sm:grid-cols-4 gap-2 text-center">
        {[['Unread', s.unread], ['Open', s.support_totals.open], ['Done', s.support_totals.done], ['Deleted', s.support_totals.deleted]].map(([l, n]) => (
          <div key={l} className="rounded-lg py-2" style={{ background: 'var(--bg-raised)' }}>
            <div className="text-lg font-semibold" style={{ color: l === 'Unread' && n ? 'var(--accent-400)' : 'var(--text-primary)' }}>{n}</div>
            <div className="text-[11px]" style={muted}>{l}</div>
          </div>
        ))}
      </div>
      {kinds.length > 0 && (
        <table className="w-full text-xs">
          <thead><tr style={muted}><th className="text-left font-normal py-1">Conversations</th><th className="font-normal">Open</th><th className="font-normal">Done</th><th className="font-normal">Deleted</th></tr></thead>
          <tbody>{kinds.map(k => (
            <tr key={k} style={{ color: 'var(--text-secondary)' }}><td className="py-1">{KIND[k] || k}</td>
              <td className="text-center">{s.support[k].open}</td><td className="text-center">{s.support[k].done}</td><td className="text-center">{s.support[k].deleted}</td></tr>
          ))}</tbody>
        </table>
      )}
      {reqKinds.length > 0 && (
        <table className="w-full text-xs">
          <thead><tr style={muted}><th className="text-left font-normal py-1">Site requests</th><th className="font-normal">Pending</th><th className="font-normal">Approved</th><th className="font-normal">Denied</th></tr></thead>
          <tbody>{reqKinds.map(k => (
            <tr key={k} style={{ color: 'var(--text-secondary)' }}><td className="py-1 capitalize">{k}</td>
              <td className="text-center">{s.requests[k].pending}</td><td className="text-center">{s.requests[k].approved}</td><td className="text-center">{s.requests[k].denied}</td></tr>
          ))}</tbody>
        </table>
      )}
    </div>
  )
}

function Conversation({ id, onChanged, onBack }) {
  const [t, setT] = useState(null)
  const [body, setBody] = useState('')
  const [files, setFiles] = useState([])
  const [busy, setBusy] = useState('')
  const [error, setError] = useState(null)
  const [purge, setPurge] = useState(false)
  const ref = useRef(null)
  useEffect(() => { setT(null); setError(null); setPurge(false); api.admin.supportThread(id).then(x => { setT(x); onChanged() }).catch(e => setError(e.message)) }, [id])
  const act = async (k, fn) => { setBusy(k); setError(null); try { await fn() } catch (e) { setError(e.message) } setBusy('') }
  const reply = () => act('reply', async () => {
    const fd = new FormData(); fd.append('body', body.trim()); files.forEach(f => fd.append('files', f))
    setT(await api.admin.supportReply(id, fd)); setBody(''); setFiles([]); onChanged()
  })
  const status = (s) => act(s, async () => { await api.admin.supportStatus(id, s); setT(x => ({ ...x, status: s })); onChanged() })
  const download = (fid, name) => act('file', async () => {
    const b = await api.admin.supportFile(id, fid); const a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = name; a.click()
  })
  if (error && !t) return <p className="text-sm p-4" style={{ color: 'var(--pastel-red)' }}>{error}</p>
  if (!t) return <div className="skeleton h-40 rounded-xl m-4"/>
  const facts = [['From', t.name || t.username], ['Email', t.email], ['Account', t.username], ['Site', t.site], ['Server', t.origin], ['Version', t.app_version], ['Page', t.page]].filter(f => f[1])
  return (
    <div className="flex flex-col h-full min-h-0">
      <div className="p-4 border-b space-y-2" style={{ borderColor: 'var(--border-subtle)' }}>
        <button className="md:hidden text-xs flex items-center gap-1" style={muted} onClick={onBack}><ArrowLeft size={12}/> Inbox</button>
        <div className="flex items-center gap-2 flex-wrap">
          <span className="text-xs px-2 py-0.5 rounded-full" style={pill(true)}>{KIND[t.kind] || t.kind}</span>
          <span className="text-xs" style={muted}>{t.status}</span>
          <div className="ml-auto flex items-center gap-2">
            {t.status !== 'done' && t.status !== 'deleted' && <button className="btn-secondary text-xs px-2.5 py-1 flex items-center gap-1" onClick={() => status('done')} disabled={!!busy}><CheckCircle2 size={12}/> Done</button>}
            {t.status !== 'open' && <button className="btn-secondary text-xs px-2.5 py-1 flex items-center gap-1" onClick={() => status('open')} disabled={!!busy}><RotateCcw size={12}/> {t.status === 'deleted' ? 'Restore' : 'Reopen'}</button>}
            {t.status !== 'deleted' && <button className="text-xs px-2 py-1 flex items-center gap-1" style={{ color: 'var(--pastel-red)' }} onClick={() => act('del', async () => { await api.admin.supportDelete(id); setT(x => ({ ...x, status: 'deleted' })); onChanged() })} disabled={!!busy}><Trash2 size={12}/> Delete</button>}
            {t.status === 'deleted' && (purge
              ? <span className="text-xs flex items-center gap-2" style={muted}>Removes it and its files for good.
                  <button style={{ color: 'var(--pastel-red)' }} onClick={() => act('purge', async () => { await api.admin.supportDelete(id, true); onChanged(); onBack() })}>Delete forever</button>
                  <button onClick={() => setPurge(false)}>Keep</button></span>
              : <button className="text-xs" style={{ color: 'var(--pastel-red)' }} onClick={() => setPurge(true)}>Delete forever…</button>)}
          </div>
        </div>
        <div className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 text-xs">
          {facts.flatMap(([k, v]) => [<span key={k} style={muted}>{k}</span>,
            <span key={k + 'v'} className="truncate" style={{ color: 'var(--text-secondary)' }}>{k === 'Email' ? <a href={`mailto:${v}`}>{v}</a> : v}</span>])}
        </div>
      </div>
      <div className="flex-1 overflow-y-auto p-4 space-y-2 min-h-0">
        {t.messages.map(m => (
          <div key={m.id} className={`rounded-xl px-3 py-2 text-sm max-w-[85%] ${m.author === 'admin' ? 'ml-auto' : ''}`}
               style={{ background: m.author === 'admin' ? 'var(--nav-active-bg)' : 'var(--bg-raised)', color: 'var(--text-primary)' }}>
            <div className="text-[11px] mb-0.5" style={muted}>{m.author === 'admin' ? (m.author_name || 'You') : (m.author_name || 'Them')} · {new Date(m.created_at).toLocaleString()}</div>
            <div className="whitespace-pre-wrap break-words">{m.body}</div>
            {(m.attachments || []).map(a => (
              <button key={a.id} className="text-xs flex items-center gap-1 mt-1" style={{ color: 'var(--accent-400)' }} onClick={() => download(a.id, a.name)}>
                <Download size={11}/> {a.name} <span style={muted}>({Math.ceil(a.size / 1024)} KB)</span></button>
            ))}
          </div>
        ))}
      </div>
      <div className="p-3 border-t space-y-2" style={{ borderColor: 'var(--border-subtle)' }}>
        <textarea className="input w-full text-sm" rows={3} value={body} onChange={e => setBody(e.target.value)}
                  placeholder={t.email ? `Reply (also emailed to ${t.email})` : 'Reply (shows in their app)'}/>
        <input ref={ref} type="file" multiple className="hidden" onChange={e => { setFiles(f => [...f, ...Array.from(e.target.files || [])].slice(0, 3)); e.target.value = '' }}/>
        <div className="flex items-center gap-3 flex-wrap">
          <button className="btn-primary text-sm px-4 py-1.5 flex items-center gap-1.5" onClick={reply} disabled={!!busy || (!body.trim() && !files.length)}>
            {busy === 'reply' ? <Loader2 size={13} className="animate-spin"/> : <Send size={13}/>} Send</button>
          <button className="text-xs flex items-center gap-1" style={muted} onClick={() => ref.current?.click()}><Paperclip size={12}/> Attach</button>
          {files.map((f, i) => <span key={i} className="text-xs flex items-center gap-1" style={muted}><FileText size={11}/> {f.name}
            <button onClick={() => setFiles(fs => fs.filter((_, j) => j !== i))} aria-label={`Remove ${f.name}`}><X size={11}/></button></span>)}
          {error && <span className="text-xs" style={{ color: 'var(--pastel-red)' }}>{error}</span>}
        </div>
      </div>
    </div>
  )
}

export default function SupportInbox() {
  const [status, setStatus] = useState('open')
  const [kind, setKind] = useState('')
  const [origin, setOrigin] = useState('')
  const [q, setQ] = useState('')
  const [query, setQuery] = useState('')
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [sel, setSel] = useState(null)
  const [tick, setTick] = useState(0)
  useEffect(() => { const t = setTimeout(() => setQuery(q), 300); return () => clearTimeout(t) }, [q])
  useEffect(() => {
    api.admin.supportList({ status, kind, origin, q: query, limit: 100 }).then(setData).catch(e => setError(e.message))
  }, [status, kind, origin, query, tick])
  useEffect(() => { const i = setInterval(() => !document.hidden && setTick(n => n + 1), 30000); return () => clearInterval(i) }, [])
  return (
    <div className="max-w-6xl mx-auto px-3 md:px-6 py-4 space-y-3">
      <div className="flex items-center gap-2">
        <Link to="/global-admin" className="text-xs flex items-center gap-1" style={muted}><ArrowLeft size={12}/> Global Admin</Link>
        <h1 className="text-lg font-semibold ml-2" style={{ color: 'var(--text-primary)' }}>Support</h1>
      </div>
      {error && <p className="text-sm" style={{ color: 'var(--pastel-red)' }}>{error}</p>}
      <div className="card p-0 overflow-hidden md:grid md:grid-cols-[360px_1fr]" style={{ minHeight: '70vh' }}>
        <div className={`${sel ? 'hidden md:flex' : 'flex'} flex-col border-r min-h-0`} style={{ borderColor: 'var(--border-subtle)' }}>
          <div className="p-3 space-y-2 border-b" style={{ borderColor: 'var(--border-subtle)' }}>
            <div className="flex gap-1 flex-wrap">
              {STATUS.map(([k, l]) => (
                <button key={k} onClick={() => setStatus(k)} className="text-xs px-2.5 py-1 rounded-full" style={pill(status === k)}>
                  {l}{data?.counts && k !== 'all' ? ` ${data.counts[k] ?? 0}` : ''}</button>
              ))}
            </div>
            <div className="relative">
              <Search size={13} className="absolute left-2.5 top-2.5" style={muted}/>
              <input className="input w-full text-sm pl-8" placeholder="Search messages, names, emails, sites" value={q} onChange={e => setQ(e.target.value)}/>
            </div>
            <div className="flex gap-2">
              <select className="input text-xs flex-1" value={kind} onChange={e => setKind(e.target.value)} aria-label="Type">
                <option value="">All types</option>{Object.entries(KIND).map(([k, l]) => <option key={k} value={k}>{l}</option>)}
              </select>
              <select className="input text-xs flex-1" value={origin} onChange={e => setOrigin(e.target.value)} aria-label="From">
                <option value="">Every server</option><option value="hosted">ourchirp.com</option><option value="self">Self-hosted</option>
              </select>
            </div>
          </div>
          <div className="flex-1 overflow-y-auto min-h-0">
            {!data && <div className="skeleton h-20 rounded-xl m-3"/>}
            {data?.items.length === 0 && <p className="text-sm p-4" style={muted}>Nothing here.</p>}
            {data?.items.map(m => (
              <button key={m.id} onClick={() => setSel(m.id)} className="w-full text-left px-3 py-2.5 border-b block"
                      style={{ borderColor: 'var(--border-subtle)', background: sel === m.id ? 'var(--bg-raised)' : 'transparent' }}>
                <div className="flex items-center gap-2">
                  {m.admin_unread && <span className="w-2 h-2 rounded-full flex-shrink-0" style={{ background: 'var(--accent-400)' }}/>}
                  <span className="text-sm truncate flex-1" style={{ color: 'var(--text-primary)', fontWeight: m.admin_unread ? 600 : 400 }}>{m.name || m.username || m.email || 'Someone'}</span>
                  <span className="text-[11px]" style={muted}>{when(m.updated_at)}</span>
                </div>
                <div className="flex items-center gap-1.5 mt-0.5">
                  <span className="text-[10px] px-1.5 rounded" style={pill(false)}>{KIND[m.kind] || m.kind}</span>
                  {m.origin && m.origin !== 'ourchirp.com' && <span className="text-[10px] truncate max-w-[120px]" style={muted}>{m.origin.replace(/^https?:\/\//, '')}</span>}
                  {m.files > 0 && <Paperclip size={10} style={muted}/>}
                  {m.last_from === 'admin' && <span className="text-[10px]" style={muted}>· answered</span>}
                </div>
                <div className="text-xs truncate mt-0.5" style={{ color: 'var(--text-secondary)' }}>{m.preview}</div>
              </button>
            ))}
          </div>
        </div>
        <div className={`${sel ? 'flex' : 'hidden md:flex'} flex-col min-h-0`}>
          {sel ? <Conversation id={sel} onChanged={() => setTick(n => n + 1)} onBack={() => setSel(null)}/>
            : <p className="text-sm m-auto p-6" style={muted}>Pick a conversation.</p>}
        </div>
      </div>
    </div>
  )
}
