import { useEffect, useRef, useState } from 'react'
import { MessageSquare, Paperclip, Send, ArrowLeft, Loader2, FileText, X, Download } from 'lucide-react'
import { api } from '../lib/api'

// Help & Support: conversations with the Chirp team (ourchirp.com), from any
// Chirp server. This device keeps the list; each conversation's key lets it
// read and answer replies. Only what's typed and attached is sent.
const KEY = 'chirp-support-threads'
const KINDS = [
  ['question', 'Question', 'How can we help?'],
  ['problem', "Something's wrong", 'What happened, and what did you expect?'],
  ['feature', 'Suggest a feature', 'What would you like Chirp to do?'],
]
const muted = { color: 'var(--text-tertiary)' }

const load = () => { try { return JSON.parse(localStorage.getItem(KEY) || '[]') } catch { return [] } }
const save = (list) => { try { localStorage.setItem(KEY, JSON.stringify(list.slice(0, 30))) } catch { /* private mode */ } }
const when = (t) => new Date(t).toLocaleString([], { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })

function Files({ files, setFiles }) {
  const ref = useRef(null)
  return (
    <div className="space-y-1.5">
      <input ref={ref} type="file" multiple className="hidden"
             accept="image/*,.txt,.log,.json,.csv,.pdf,.zip,.wav,.mp3,.m4a,.flac,.yaml,.yml"
             onChange={e => { setFiles(f => [...f, ...Array.from(e.target.files || [])].slice(0, 3)); e.target.value = '' }}/>
      <button type="button" className="text-xs flex items-center gap-1.5" style={muted} onClick={() => ref.current?.click()} disabled={files.length >= 3}>
        <Paperclip size={12}/> Attach files (up to 3, 10 MB each)</button>
      {files.map((f, i) => (
        <div key={i} className="flex items-center gap-2 text-xs" style={{ color: 'var(--text-secondary)' }}>
          <FileText size={12}/> <span className="truncate">{f.name}</span> <span style={muted}>{Math.ceil(f.size / 1024)} KB</span>
          <button onClick={() => setFiles(fs => fs.filter((_, j) => j !== i))} aria-label={`Remove ${f.name}`}><X size={12}/></button>
        </div>
      ))}
    </div>
  )
}

function Thread({ entry, onBack, onUpdate }) {
  const [t, setT] = useState(null)
  const [body, setBody] = useState('')
  const [files, setFiles] = useState([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const refresh = () => api.support.thread(entry.id, entry.token).then(x => { setT(x); onUpdate(x, true) }).catch(e => setError(e.message))
  useEffect(() => { refresh(); const i = setInterval(() => !document.hidden && refresh(), 30000); return () => clearInterval(i) }, [entry.id])
  const send = async () => {
    if (!body.trim() && !files.length) return
    setBusy(true); setError(null)
    try {
      const fd = new FormData(); fd.append('token', entry.token); fd.append('body', body.trim())
      files.forEach(f => fd.append('files', f))
      const x = await api.support.answer(entry.id, fd)
      setT(x); onUpdate(x, true); setBody(''); setFiles([])
    } catch (e) { setError(e.message) }
    setBusy(false)
  }
  const download = async (fid, name) => {
    try {
      const b = await api.support.file(entry.id, fid, entry.token)
      const a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = name; a.click()
    } catch (e) { setError(e.message) }
  }
  return (
    <div className="space-y-3">
      <button className="text-xs flex items-center gap-1" style={muted} onClick={onBack}><ArrowLeft size={12}/> All conversations</button>
      {!t && !error && <div className="skeleton h-24 rounded-xl"/>}
      {t && (
        <>
          <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
            {t.messages.map(m => (
              <div key={m.id} className={`rounded-xl px-3 py-2 text-sm max-w-[88%] ${m.author === 'admin' ? '' : 'ml-auto'}`}
                   style={{ background: m.author === 'admin' ? 'var(--bg-raised)' : 'var(--nav-active-bg)', color: 'var(--text-primary)' }}>
                <div className="text-[11px] mb-0.5" style={muted}>{m.author === 'admin' ? 'Chirp support' : 'You'} · {when(m.created_at)}</div>
                <div className="whitespace-pre-wrap break-words">{m.body}</div>
                {(m.attachments || []).map(a => (
                  <button key={a.id} className="text-xs flex items-center gap-1 mt-1" style={{ color: 'var(--accent-400)' }} onClick={() => download(a.id, a.name)}>
                    <Download size={11}/> {a.name}</button>
                ))}
              </div>
            ))}
          </div>
          {t.status === 'done' && <p className="text-xs" style={muted}>Marked solved. Write again to reopen it.</p>}
          <textarea className="input w-full text-sm" rows={3} value={body} onChange={e => setBody(e.target.value)} placeholder="Write a reply"/>
          <Files files={files} setFiles={setFiles}/>
          <button className="btn-primary text-sm px-4 py-2 flex items-center gap-1.5" onClick={send} disabled={busy}>
            {busy ? <Loader2 size={13} className="animate-spin"/> : <Send size={13}/>} Send</button>
        </>
      )}
      {error && <p className="text-xs" style={{ color: 'var(--pastel-red)' }}>{error}</p>}
    </div>
  )
}

export default function SupportChat({ isAdmin }) {
  const [list, setList] = useState(load)
  const [open, setOpen] = useState(null)
  const [kind, setKind] = useState('question')
  const [message, setMessage] = useState('')
  const [email, setEmail] = useState('')
  const [files, setFiles] = useState([])
  const [diag, setDiag] = useState(null)         // server log summary, editable before sending
  const [withAppDiag, setWithAppDiag] = useState(false)
  const [state, setState] = useState(null)
  useEffect(() => save(list), [list])

  // viewing: the person has seen it. Otherwise a reply since they last looked is new.
  const update = (t, viewing) => setList(l => l.map(x => x.id !== t.id ? x : viewing
    ? { ...x, status: t.status, seen: t.updated_at, unread: false }
    : { ...x, status: t.status, unread: t.messages[t.messages.length - 1]?.author === 'admin' && t.updated_at !== x.seen }))
  useEffect(() => {
    load().slice(0, 10).forEach(x => api.support.thread(x.id, x.token).then(t => update(t, false))
      .catch(e => { if (/not found/i.test(e.message)) setList(l => l.filter(y => y.id !== x.id)) }))
  }, [])

  const loadDiag = async () => {
    setState('Collecting the server summary…')
    try { setDiag((await api.support.diagnostics()).text); setState(null) } catch (e) { setState(e.message) }
  }

  const send = async () => {
    if (message.trim().length < 5) { setState('Write a few words first.'); return }
    setState('sending')
    try {
      const fd = new FormData()
      fd.append('kind', kind); fd.append('message', message.trim()); fd.append('page', 'app')
      if (email.trim()) fd.append('email', email.trim())
      files.forEach(f => fd.append('files', f))
      if (diag) fd.append('files', new File([diag], 'server-summary.txt', { type: 'text/plain' }))
      if (withAppDiag) {
        const { buildReport } = await import('../lib/appDiagnostics')
        fd.append('files', new File([await buildReport()], 'app-diagnostics.txt', { type: 'text/plain' }))
      }
      const r = await api.support.start(fd)
      const entry = { id: r.id, token: r.token, title: message.trim().slice(0, 70), kind, created: new Date().toISOString(), status: 'open' }
      setList(l => [entry, ...l]); setMessage(''); setFiles([]); setDiag(null); setWithAppDiag(false); setState('sent')
    } catch (e) { setState(e.message || 'Couldn\u2019t send. Try again.') }
  }

  if (open) return <Thread entry={open} onBack={() => setOpen(null)} onUpdate={update}/>

  return (
    <div className="space-y-4">
      <p className="text-xs" style={muted}>Messages go to the people who make Chirp, from any Chirp server. Only what you write and attach is sent.</p>
      {list.length > 0 && (
        <div className="space-y-1.5">
          {list.map(x => (
            <button key={x.id} onClick={() => setOpen(x)}
                    className="w-full text-left rounded-xl px-3 py-2 flex items-center gap-2" style={{ background: 'var(--bg-raised)' }}>
              <MessageSquare size={13} style={{ color: x.unread ? 'var(--accent-400)' : 'var(--text-tertiary)' }}/>
              <span className="text-sm flex-1 truncate" style={{ color: 'var(--text-primary)', fontWeight: x.unread ? 600 : 400 }}>{x.title}</span>
              <span className="text-[11px]" style={muted}>{x.unread ? 'New reply' : x.status === 'done' ? 'Solved' : 'Open'}</span>
            </button>
          ))}
        </div>
      )}
      <div className="space-y-2">
        <div className="flex flex-wrap gap-1.5">
          {KINDS.map(([k, label]) => (
            <button key={k} onClick={() => { setKind(k); setState(null) }} className="text-xs px-3 py-1.5 rounded-full font-medium"
                    style={kind === k ? { background: 'var(--nav-active-bg)', color: 'var(--accent-400)' } : { background: 'var(--bg-raised)', color: 'var(--text-tertiary)' }}>
              {label}</button>
          ))}
        </div>
        <textarea className="input w-full text-sm" rows={4} value={message} onChange={e => setMessage(e.target.value)}
                  placeholder={KINDS.find(x => x[0] === kind)[2]}/>
        <input className="input w-full text-sm" type="email" value={email} onChange={e => setEmail(e.target.value)}
               placeholder="Email (optional, for replies by email too)" autoComplete="email"/>
        <Files files={files} setFiles={setFiles}/>
        <label className="flex items-center gap-1.5 text-xs cursor-pointer" style={muted}>
          <input type="checkbox" checked={withAppDiag} onChange={e => setWithAppDiag(e.target.checked)} className="w-3.5 h-3.5 accent-chirp-500"/>
          Attach app diagnostics</label>
        {isAdmin && !diag && <button className="text-xs" style={{ color: 'var(--accent-400)' }} onClick={loadDiag}>Attach a server log summary…</button>}
        {diag !== null && (
          <div className="space-y-1">
            <p className="text-[11px]" style={muted}>Server summary (keys, passwords, emails and addresses are already hidden). Edit or remove anything before sending.</p>
            <textarea className="input w-full text-[11px] font-mono" rows={6} value={diag} onChange={e => setDiag(e.target.value)}/>
            <button className="text-xs" style={muted} onClick={() => setDiag(null)}>Don't attach it</button>
          </div>
        )}
        <div className="flex items-center gap-3">
          <button onClick={send} disabled={state === 'sending'} className="btn-primary text-sm px-4 py-2">{state === 'sending' ? 'Sending…' : 'Send'}</button>
          {state === 'sent' && <span className="text-xs" style={{ color: 'var(--pastel-green)' }}>Sent. Replies show up here.</span>}
          {state && !['sent', 'sending'].includes(state) && <span className="text-xs" style={{ color: 'var(--pastel-red)' }}>{state}</span>}
        </div>
        <button className="text-[11px]" style={muted} onClick={async () => {
          try {
            const [{ buildReport }, { saveText }] = await Promise.all([import('../lib/appDiagnostics'), import('../lib/download')])
            await saveText(await buildReport(), `chirp-app-diagnostics-${new Date().toISOString().slice(0, 16).replace(/[:T]/g, '-')}.txt`)
          } catch (e) { setState(e.message) }
        }}>Save app diagnostics to a file</button>
      </div>
    </div>
  )
}
