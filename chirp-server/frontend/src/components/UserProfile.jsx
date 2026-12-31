import { useEffect, useState, useRef } from 'react'
import { Lock, Bell, Check, AlertCircle, Eye, EyeOff, Save, Feather, Leaf, RefreshCw, LogOut, Camera, Trash2, UserX, Server, MessageSquare, Watch, Tv, Smartphone, Vibrate, ChevronRight, Palette, BookOpen } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { api } from '../lib/api'
import { format } from 'date-fns'
import UnifiedCard from './UnifiedCard'
import { InatRefreshInline } from './Settings'
import { hasServerPicker, openServerPicker, native, isApp } from '../native'
import { hapticsEnabled, setHapticsEnabled, hapticEvent } from '../lib/haptics'
import { tokenStore } from '../lib/api'
import { TVLinkForm } from './TVLink'
import StoreBadge from './StoreBadge'
import { IPHONE_APP_STORE_URL } from '../lib/appStore'
import SupportChat from './SupportChat'

// ── Field wrapper ─────────────────────────────────────────────────────────────
function Field({ label, hint, error, children }) {
  return (
    <div className="space-y-1.5">
      <label className="block space-y-1.5">
        <span className="block text-sm font-medium" style={{ color: 'var(--text-primary)' }}>{label}</span>
        {children}
      </label>
      {hint && !error && <p className="text-xs" style={{ color: 'var(--text-tertiary)' }}>{hint}</p>}
      {error && <p className="text-xs flex items-center gap-1" style={{ color: '#f87171' }}><AlertCircle size={11}/>{error}</p>}
    </div>
  )
}

// ── Section card ──────────────────────────────────────────────────────────────
function Section({ id, icon, title, color = 'var(--accent-400)', fallbackOpen = null, children }) {
  return (
    <UnifiedCard id={id} title={title} icon={icon} color={color} fallbackOpen={fallbackOpen} variant="stripe">
      <div className="space-y-4">{children}</div>
    </UnifiedCard>
  )
}

// ── Toast ─────────────────────────────────────────────────────────────────────
function Toast({ msg, type }) {
  return (
    <div className="fixed bottom-6 left-1/2 -translate-x-1/2 z-50 animate-fade-in"
         style={{ pointerEvents: 'none' }}>
      <div className="flex items-center gap-2.5 px-5 py-3 rounded-xl shadow-xl text-sm font-medium"
           style={{
             background: type === 'error' ? '#2d1212' : '#0f2d14',
             border: `1px solid ${type === 'error' ? '#f87171' : 'var(--accent-400)'}40`,
             color: type === 'error' ? '#f87171' : 'var(--accent-400)',
           }}>
        {type === 'error' ? <AlertCircle size={15}/> : <Check size={15}/>}
        {msg}
      </div>
    </div>
  )
}

// ── Avatar ────────────────────────────────────────────────────────────────────
function Avatar({ name, size = 64, photoUrl }) {
  const letter = (name || '?')[0].toUpperCase()
  const colors = [
    ['#f97316','#dc2626'], ['#22d3ee','#3b82f6'],
    ['#a78bfa','#ec4899'], ['#22c55e','#14b8a6'],
  ]
  const pair = colors[(letter.charCodeAt(0)) % colors.length]
  if (photoUrl) {
    return (
      <img src={photoUrl} alt={name || 'avatar'}
           style={{
             width: size, height: size, borderRadius: '50%', flexShrink: 0,
             objectFit: 'cover',
             boxShadow: `0 0 0 2px var(--bg-base), 0 0 0 4px ${pair[0]}40`,
           }}/>
    )
  }
  return (
    <div style={{
      width: size, height: size, borderRadius: '50%', flexShrink: 0,
      background: `linear-gradient(135deg, ${pair[0]}, ${pair[1]})`,
      display: 'flex', alignItems: 'center', justifyContent: 'center',
      fontSize: size * 0.38, fontWeight: 800, color: '#fff',
      boxShadow: `0 0 0 2px var(--bg-base), 0 0 0 4px ${pair[0]}40`,
    }}>
      {letter}
    </div>
  )
}

// ── Password field ────────────────────────────────────────────────────────────
function PwInput({ value, onChange, placeholder, autoComplete }) {
  const [show, setShow] = useState(false)
  return (
    <div className="relative">
      <input type={show ? 'text' : 'password'} className="input pr-10 w-full"
             value={value} onChange={e => onChange(e.target.value)} placeholder={placeholder} autoComplete={autoComplete}/>
      <button type="button" aria-label={show ? 'Hide' : 'Show'} onClick={() => setShow(s => !s)}
              className="absolute right-3 top-1/2 -translate-y-1/2 opacity-40 hover:opacity-70 transition-opacity">
        {show ? <EyeOff size={14}/> : <Eye size={14}/>}
      </button>
    </div>
  )
}

// ── Toggle pill ───────────────────────────────────────────────────────────────
function Toggle({ checked, onChange, label, sub }) {
  return (
    <label className="flex items-start gap-3 cursor-pointer group">
      <div className="flex-1 min-w-0">
        <p className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>{label}</p>
        {sub && <p className="text-xs mt-0.5" style={{ color: 'var(--text-tertiary)' }}>{sub}</p>}
      </div>
      <div className="relative flex-shrink-0 mt-0.5">
        <input type="checkbox" className="sr-only" checked={checked} onChange={e => onChange(e.target.checked)}/>
        <div className="w-10 h-5 rounded-full transition-all duration-200"
             style={{ background: checked ? 'var(--accent-500)' : 'var(--bg-raised)', border: '1px solid var(--border-default)' }}>
          <div className="w-4 h-4 rounded-full bg-white absolute top-0.5 transition-all duration-200"
               style={{ left: checked ? '22px' : '2px', boxShadow: '0 1px 3px rgba(0,0,0,.4)' }}/>
        </div>
      </div>
    </label>
  )
}

// ── Main page ─────────────────────────────────────────────────────────────────
// Standard conversion — PushManager.subscribe() needs applicationServerKey
// as a Uint8Array, not the base64url string the server returns it as.
function urlBase64ToUint8Array(base64String) {
  const padding = '='.repeat((4 - (base64String.length % 4)) % 4)
  const base64 = (base64String + padding).replace(/-/g, '+').replace(/_/g, '/')
  const rawData = window.atob(base64)
  const outputArray = new Uint8Array(rawData.length)
  for (let i = 0; i < rawData.length; i++) outputArray[i] = rawData.charCodeAt(i)
  return outputArray
}

export function PushNotificationSection() {
  // 'unsupported' | 'checking' | 'default' | 'denied' | 'subscribed' | 'available'
  const [status, setStatus] = useState('checking')
  const [busy, setBusy] = useState(false)
  const [testResult, setTestResult] = useState(null)  // null | 'ok' | error string
  const [currentEndpoint, setCurrentEndpoint] = useState(null)
  const [digestPush, setDigestPush] = useState(false)
  const [digestPushSaving, setDigestPushSaving] = useState(false)

  useEffect(() => {
    api.auth.me().then(p => setDigestPush(p?.notify_daily_digest_push ?? false)).catch(() => {})
  }, [])

  const toggleDigestPush = async (next) => {
    setDigestPush(next)
    setDigestPushSaving(true)
    try {
      await api.auth.updateProfile({ notify_daily_digest_push: next })
    } catch (e) {
      setDigestPush(!next)
    }
    setDigestPushSaving(false)
  }

  useEffect(() => {
    (async () => {
      if (!('serviceWorker' in navigator) || !('PushManager' in window)) {
        setStatus('unsupported')
        return
      }
      if (Notification.permission === 'denied') {
        setStatus('denied')
        return
      }
      try {
        const reg = await navigator.serviceWorker.ready
        const sub = await reg.pushManager.getSubscription()
        if (sub) {
          setCurrentEndpoint(sub.endpoint)
          setStatus('subscribed')
        } else {
          setStatus(Notification.permission === 'granted' ? 'available' : 'default')
        }
      } catch (e) {
        setStatus('unsupported')
      }
    })()
  }, [])

  const enable = async () => {
    setBusy(true)
    try {
      const permission = await Notification.requestPermission()
      if (permission !== 'granted') {
        setStatus(permission === 'denied' ? 'denied' : 'default')
        setBusy(false)
        return
      }
      const { public_key } = await api.push.vapidPublicKey()
      const reg = await navigator.serviceWorker.ready
      const sub = await reg.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: urlBase64ToUint8Array(public_key),
      })
      const json = sub.toJSON()
      await api.push.subscribe({ endpoint: json.endpoint, keys: json.keys, user_agent: navigator.userAgent })
      setCurrentEndpoint(json.endpoint)
      setStatus('subscribed')
    } catch (e) {
      console.error('Push subscribe failed:', e)
      setStatus('default')
    }
    setBusy(false)
  }

  const disable = async () => {
    setBusy(true)
    try {
      const reg = await navigator.serviceWorker.ready
      const sub = await reg.pushManager.getSubscription()
      if (sub) {
        await api.push.unsubscribe(sub.endpoint).catch(() => {})
        await sub.unsubscribe()
      }
      setCurrentEndpoint(null)
      setStatus('available')
    } catch (e) {
      console.error('Push unsubscribe failed:', e)
    }
    setBusy(false)
  }

  const sendTest = async () => {
    if (!currentEndpoint) return
    setTestResult(null)
    try {
      await api.push.test(currentEndpoint)
      setTestResult('ok')
    } catch (e) {
      setTestResult(e?.message || 'Failed')
    }
    setTimeout(() => setTestResult(null), 5000)
  }

  if (status === 'unsupported') return null  // nothing this browser can do

  return (
    <Section id="me:push" fallbackOpen={false} icon={Bell} title="Device Notifications" color="#4ade80">
      <p className="text-xs" style={{ color: 'var(--text-tertiary)' }}>
        Alerts on this device, even when Chirp is closed. They cover the same birds as your email alerts.
      </p>

      {status === 'denied' && (
        <div className="flex items-center gap-2 p-3 rounded-lg text-xs"
             style={{ background: 'rgba(248,113,113,.08)', border: '1px solid rgba(248,113,113,.2)', color: '#f87171' }}>
          <AlertCircle size={13} style={{ flexShrink: 0 }}/>
          Notifications are blocked for this site in your browser. Re-enable them in your browser's
          site settings, then reload this page.
        </div>
      )}

      {(status === 'default' || status === 'available') && (
        <button onClick={enable} disabled={busy} className="btn-primary flex items-center gap-1.5 text-sm">
          {busy ? <span className="animate-spin">⟳</span> : <Bell size={13}/>}
          Enable on this device
        </button>
      )}

      {status === 'subscribed' && (
        <div className="space-y-2">
          <p className="text-xs flex items-center gap-1.5" style={{ color: '#4ade80' }}>
            <Check size={13}/> Enabled on this device
          </p>
          <div className="flex items-center gap-2">
            <button onClick={sendTest} className="text-xs px-2.5 py-1.5 rounded-lg"
                    style={{ background: 'var(--bg-raised)', color: 'var(--text-secondary)', border: '1px solid var(--border-subtle)' }}>
              Send test notification
            </button>
            <button onClick={disable} disabled={busy} className="text-xs px-2.5 py-1.5 rounded-lg"
                    style={{ background: 'var(--bg-raised)', color: 'var(--text-secondary)', border: '1px solid var(--border-subtle)' }}>
              Disable
            </button>
          </div>
          {testResult === 'ok' && <p className="text-xs" style={{ color: '#4ade80' }}>Sent. It should show up any second.</p>}
          {testResult && testResult !== 'ok' && <p className="text-xs" style={{ color: '#f87171' }}>{testResult}</p>}
          <div className="pt-2 mt-2" style={{ borderTop: '1px solid var(--border-subtle)' }}>
            <Toggle checked={digestPush} onChange={toggleDigestPush}
                    label={digestPushSaving ? 'Daily digest (saving…)' : 'Daily digest'}
                    sub="The day's summary as a push alert. The email has a separate switch."/>
          </div>
        </div>
      )}
    </Section>
  )
}

// ── Haptics (iPhone app) ──────────────────────────────────────────────────────
// Stored on this device only, like the rest of the app's feel.
function HapticsSection() {
  const [on, setOn] = useState(hapticsEnabled())
  const flip = (next) => {
    setHapticsEnabled(next); setOn(next)
    if (next) hapticEvent('success')
  }
  return (
    <Section id="me:haptics" fallbackOpen={false} icon={Vibrate} title="Haptics">
      <Toggle checked={on} onChange={flip} label="Vibrate on taps and events"
              sub="For taps, pulling to refresh and new birds. This iPhone only."/>
    </Section>
  )
}

// ── One row in a list card ────────────────────────────────────────────────────
function Row({ icon: Icon, img, title, text, tone, action, children, first }) {
  return (
    <div className="py-3" style={{ borderTop: first ? 'none' : '1px solid var(--border-subtle)' }}>
      <div className="flex items-center gap-3 flex-wrap">
        {img
          ? <img src={img} alt="" className="w-9 h-9 rounded-lg flex-shrink-0"/>
          : <span className="w-9 h-9 rounded-lg flex items-center justify-center flex-shrink-0"
                  style={{ background: 'var(--nav-active-bg)', color: 'var(--accent-400)' }}><Icon size={16}/></span>}
        <div className="flex-1" style={{ minWidth: 170 }}>
          <p className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>{title}</p>
          {text && <p className="text-xs mt-0.5" style={{ color: tone || 'var(--text-tertiary)' }}>{text}</p>}
        </div>
        {action}
      </div>
      {children}
    </div>
  )
}

function Group({ title, children }) {
  return (
    <section className="space-y-3">
      <h2 className="text-sm font-semibold px-1 pt-2" style={{ color: 'var(--text-secondary)' }}>{title}</h2>
      {children}
    </section>
  )
}

// A link to a page elsewhere in the app.
function LinkRow({ icon, title, text, onClick, first }) {
  return (
    <button type="button" onClick={onClick} className="w-full text-left tactile-press block">
      <Row icon={icon} title={title} text={text} first={first}
           action={<ChevronRight size={16} style={{ color: 'var(--text-tertiary)' }}/>}/>
    </button>
  )
}

// ── Server (picker builds only) ───────────────────────────────────────────────
function ServerSection() {
  return (
    <div className="card px-4">
      <Row first icon={Server} title={window.location.host} text="You stay signed in here when you switch."
           action={<button onClick={openServerPicker} className="btn-secondary text-xs px-3 py-1.5 flex-shrink-0">Change server</button>}/>
    </div>
  )
}

// ── Apple Watch ───────────────────────────────────────────────────────────────
// iPhone app with the watch app only: shows whether a watch is ready and
// sends it the sign-in again (it's also sent by itself once a week).
const WATCH_TEXT = {
  sent: 'Sent. Open Chirp on the watch.',
  current: 'Signed in.',
  'no-watch': 'No Apple Watch is paired with this iPhone.',
  'not-installed': 'Install Chirp from the Watch app on this iPhone, then send again.',
}
function WatchRow() {
  const [show, setShow] = useState(false)
  const [state, setState] = useState(null)
  useEffect(() => { native.watch.available().then(setShow) }, [])
  if (!show) return null
  const send = async () => {
    setState('sending')
    const key = `${localStorage.getItem('chirp_user') || ''}|${tokenStore.getActiveInstanceId?.() || ''}`
    setState(await native.watch.sync({ key, force: true, getToken: () => api.auth.watchToken() }))
  }
  const text = state === 'sending' ? 'Sending…' : state ? (WATCH_TEXT[state] || `Couldn\u2019t send (${state.replace(/^failed: /, '')}).`) : 'Live Detect on your wrist. The watch signs in through this iPhone.'
  return (
    <Row icon={Watch} title="Apple Watch" text={text}
         tone={state && !['sent', 'current', 'sending'].includes(state) ? 'var(--pastel-red)' : undefined}
         action={<button onClick={send} disabled={state === 'sending'} className="btn-secondary text-xs px-3 py-1.5 flex-shrink-0">Sign in the watch</button>}/>
  )
}

// ── The other apps ────────────────────────────────────────────────────────────
// Chirp Lite (/lite) is the simple, picture-first view. Choosing it is saved
// to the account, so the web app and the iPhone app open Lite until its menu
// switches back.
function AppsCard() {
  const [busy, setBusy] = useState(false)
  const openLite = async () => {
    setBusy(true)
    try { await api.auth.updateProfile({ ui_mode: 'lite' }) } catch {}
    window.location.href = '/lite/'
  }
  return (
    <div className="card px-4">
      <Row first img="/lite-icon.svg" title="Chirp Lite" text="Today's birds, big photos and one-tap sounds. To come back, use its menu."
           action={<button onClick={openLite} disabled={busy} className="btn-secondary text-xs px-3 py-1.5 flex-shrink-0">{busy ? 'Opening…' : 'Switch to Lite'}</button>}/>
      {!isApp() && (
        <Row icon={Smartphone} title="iPhone and iPad"
             text={IPHONE_APP_STORE_URL
               ? 'Alerts and Live Detect on your phone. The Apple Watch app comes with it.'
               : 'Until the app is out, open this site in Safari and choose Share, then Add to Home Screen.'}
             action={<StoreBadge kind="iphone"/>}/>
      )}
      <WatchRow/>
      <Row img="/about-img/chirp-live-icon.png" title="Chirp Live"
           text="Names birds on a walk, even with no signal. Sign in with this account and each walk is saved here too."
           action={<StoreBadge kind="live"/>}/>
      <Row icon={Tv} title="Apple TV" text="Open Chirp on the TV, then type the code it shows."
           action={<StoreBadge kind="tv"/>}>
        <div className="mt-3"><TVLinkForm/></div>
      </Row>
    </div>
  )
}

// ── Help & feedback ───────────────────────────────────────────────────────────
// Questions, problems and feature ideas go to the server's admins
// (api/support.py), signed with this account.
function FeedbackSection({ isAdmin }) {
  return (
    <Section id="me:feedback" fallbackOpen={false} icon={MessageSquare} title="Messages to support">
      <SupportChat isAdmin={isAdmin}/>
    </Section>
  )
}

// ── Blocked people ────────────────────────────────────────────────────────────
// People whose notes are hidden from you (Block, on any note).
function BlockedPeopleSection() {
  const [blocked, setBlocked] = useState(null)
  useEffect(() => { api.moderation.blocks().then(setBlocked).catch(() => setBlocked([])) }, [])
  const unblock = async (name) => {
    try { await api.moderation.unblock(name); setBlocked(b => b.filter(x => x !== name)) } catch {}
  }
  return (
    <Section id="me:blocked" fallbackOpen={false} icon={UserX} title="Blocked people">
      {blocked === null ? null : blocked.length === 0 ? (
        <p className="text-sm" style={{ color: 'var(--text-tertiary)' }}>
          Nobody. To report a note or block the person who wrote it, tap ⋯ on the note.
        </p>
      ) : (
        <ul className="space-y-2">
          {blocked.map(name => (
            <li key={name} className="flex items-center justify-between text-sm" style={{ color: 'var(--text-primary)' }}>
              {name}
              <button onClick={() => unblock(name)} className="btn-ghost text-xs px-3 py-1">Unblock</button>
            </li>
          ))}
        </ul>
      )}
    </Section>
  )
}

// ── Delete account ────────────────────────────────────────────────────────────
// Required by the App Store for apps that let people create an account.
function DeleteAccountSection() {
  const [open, setOpen] = useState(false)
  const [password, setPassword] = useState('')
  const [typed, setTyped] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  const submit = async (e) => {
    e.preventDefault()
    if (!ready) return
    setBusy(true); setError(null)
    try {
      await api.auth.deleteAccount(password)
      localStorage.removeItem('chirp_token')
      window.location.replace('/login')
    } catch (err) {
      setError(err.message || 'Could not delete the account')
      setBusy(false)
    }
  }

  const ready = !!password && typed.trim().toLowerCase() === 'delete'

  return (
    <div className="rounded-2xl p-4" style={{ border: '1px solid rgba(248,113,113,0.25)', background: 'rgba(248,113,113,0.04)' }}>
      <div className="flex items-center gap-2">
        <Trash2 size={15} style={{ color: '#f87171' }}/>
        <p className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>Delete account</p>
        {!open && (
          <button className="ml-auto text-xs font-medium px-3 py-1.5 rounded-lg" onClick={() => setOpen(true)}
                  style={{ color: '#f87171', border: '1px solid rgba(248,113,113,0.25)' }}>
            Delete…
          </button>
        )}
      </div>
      {open && (
        <form onSubmit={submit} className="mt-3 space-y-3">
          <p className="text-xs" style={{ color: 'var(--text-secondary)', lineHeight: 1.5 }}>
            This deletes your sign-in, notes and alerts at every location you belong to, for good. Recordings and
            detections stay with the location.
          </p>
          <input className="input" type="password" required autoComplete="current-password"
                 placeholder="Your password" value={password} onChange={e => setPassword(e.target.value)}/>
          <input className="input" type="text" autoComplete="off" autoCapitalize="none" autoCorrect="off" spellCheck={false}
                 aria-label="Type delete to confirm" placeholder="Type delete to confirm"
                 value={typed} onChange={e => setTyped(e.target.value)}/>
          {error && <p className="text-xs flex items-center gap-1" style={{ color: '#f87171' }}><AlertCircle size={12}/> {error}</p>}
          <div className="flex gap-2">
            <button type="submit" disabled={busy || !ready}
                    className="px-3 py-2 rounded-lg text-sm font-semibold"
                    style={{ background: '#dc2626', color: '#fff', opacity: busy || !ready ? 0.6 : 1 }}>
              {busy ? 'Deleting…' : 'Delete my account'}
            </button>
            <button type="button" className="btn-ghost text-sm" onClick={() => { setOpen(false); setPassword(''); setTyped(''); setError(null) }}>Cancel</button>
          </div>
        </form>
      )}
    </div>
  )
}

export default function UserProfile() {
  const navigate = useNavigate()
  const [profile, setProfile]         = useState(null)
  const [loading, setLoading]         = useState(true)

  // Identity form
  const [displayName, setDisplayName] = useState('')
  const [email, setEmail]             = useState('')
  const [identitySaving, setIdentitySaving] = useState(false)
  const [identityErrors, setIdentityErrors] = useState({})

  // Photo upload
  const [photoUploading, setPhotoUploading] = useState(false)
  const photoInputRef = useRef(null)

  // Password form
  const [currentPw, setCurrentPw]     = useState('')
  const [newPw, setNewPw]             = useState('')
  const [confirmPw, setConfirmPw]     = useState('')
  const [pwSaving, setPwSaving]       = useState(false)
  const [pwErrors, setPwErrors]       = useState({})

  // iNaturalist token (submitters + admins)
  const [inatToken,    setInatToken]    = useState('')
  const [inatHasToken, setInatHasToken] = useState(false)
  const [inatSaving,   setInatSaving]   = useState(false)
  const [oauthUsername, setOauthUsername] = useState('')
  const [oauthPassword, setOauthPassword] = useState('')
  const [oauthClientId, setOauthClientId] = useState('')
  const [oauthClientSecret, setOauthClientSecret] = useState('')
  const [oauthSaving, setOauthSaving] = useState(false)
  const [hasOauth, setHasOauth] = useState(false)

  // Toast
  const [toast, setToast]             = useState(null)
  const toastRef                      = useRef(null)

  const showToast = (msg, type = 'success') => {
    setToast({ msg, type })
    clearTimeout(toastRef.current)
    toastRef.current = setTimeout(() => setToast(null), 3000)
  }

  useEffect(() => {
    api.auth.getProfile()
      .then(p => {
        setProfile(p)
        setDisplayName(p.display_name || '')
        setEmail(p.email || '')
        setInatHasToken(p.has_inat_token ?? false)
        setOauthUsername(p.inat_username || '')
        setHasOauth(p.has_inat_oauth ?? false)
      })
      .catch(() => showToast('Could not load profile', 'error'))
      .finally(() => setLoading(false))
  }, [])

  const handlePhotoUpload = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    if (!file.type.startsWith('image/')) {
      showToast("That isn't a picture", 'error')
      return
    }
    if (file.size > 8 * 1024 * 1024) {
      showToast('Pick a picture under 8 MB', 'error')
      return
    }
    setPhotoUploading(true)
    try {
      const res = await api.auth.uploadPhoto(file)
      setProfile(p => ({ ...p, photo_url: res.photo_url }))
      showToast('Profile photo updated')
    } catch (err) {
      showToast(err.message || "Couldn't upload the photo", 'error')
    } finally {
      setPhotoUploading(false)
      if (photoInputRef.current) photoInputRef.current.value = ''
    }
  }

  const saveIdentity = async () => {
    const errs = {}
    if (email && !email.includes('@')) errs.email = 'Enter a valid email address'
    if (Object.keys(errs).length) { setIdentityErrors(errs); return }
    setIdentityErrors({})
    setIdentitySaving(true)
    try {
      const res = await api.auth.updateProfile({ display_name: displayName, email })
      setProfile(p => ({ ...p, ...res }))
      showToast('Profile updated')
    } catch (e) {
      showToast(e.message || "Couldn't save", 'error')
    } finally {
      setIdentitySaving(false)
    }
  }

  const savePassword = async () => {
    const errs = {}
    if (!newPw) errs.newPw = 'Enter a new password'
    else if (newPw.length < 6) errs.newPw = 'Must be at least 6 characters'
    if (newPw !== confirmPw) errs.confirmPw = "The two don't match"
    if (Object.keys(errs).length) { setPwErrors(errs); return }
    setPwErrors({})
    setPwSaving(true)
    try {
      await api.auth.updateProfile({ current_password: currentPw, new_password: newPw })
      setCurrentPw(''); setNewPw(''); setConfirmPw('')
      showToast('Password changed')
    } catch (e) {
      const msg = e.message || ''
      if (msg.toLowerCase().includes('current')) setPwErrors({ currentPw: "That isn't your current password" })
      else showToast(msg || "Couldn't change the password", 'error')
    } finally {
      setPwSaving(false)
    }
  }

  const saveInatToken = async (value) => {
    const token = value.trim()
    setInatSaving(true)
    try {
      await api.auth.updateProfile({ inat_api_token: token })
      setInatHasToken(!!token)
      setInatToken('')
      showToast(token ? 'Token saved' : 'Token removed')
    } catch {
      showToast("Couldn't save the token", 'error')
    } finally {
      setInatSaving(false)
    }
  }

  const saveOauth = async () => {
    setOauthSaving(true)
    try {
      await api.auth.updateProfile({
        inat_username: oauthUsername,
        inat_password: oauthPassword,
        inat_oauth_client_id: oauthClientId,
        inat_oauth_client_secret: oauthClientSecret,
      })
      setHasOauth(!!(oauthUsername && oauthClientId))
      setOauthPassword(''); setOauthClientSecret('')
      showToast('iNaturalist sign-in saved')
    } catch (e) { showToast(e.message || "Couldn't save", 'error') }
    setOauthSaving(false)
  }

  const signOut = () => {
    localStorage.removeItem('chirp_token')
    navigate('/login', { replace: true })
    window.location.reload()
  }

  const detailsChanged = !!profile && (displayName !== (profile.display_name || '') || email !== (profile.email || ''))

  if (loading) return (
    <div className="page-root flex items-center justify-center min-h-64">
      <div className="flex flex-col items-center gap-3 animate-pulse">
        <Feather size={28} style={{ color: 'var(--accent-400)' }}/>
        <p className="text-sm" style={{ color: 'var(--text-tertiary)' }}>Loading…</p>
      </div>
    </div>
  )

  const canSubmit = profile?.role === 'admin' || profile?.role === 'submitter'
  const ROLE = { admin: 'Admin', submitter: 'Submitter', viewer: 'Viewer' }

  return (
    <div className="page-root max-w-xl mx-auto space-y-4">
      {toast && <Toast msg={toast.msg} type={toast.type}/>}

      {/* Who you are */}
      <div className="flex items-center gap-4 px-1">
        <div className="relative flex-shrink-0">
          <Avatar name={profile?.display_name || profile?.username} photoUrl={profile?.photo_url} size={60}/>
          <input ref={photoInputRef} type="file" accept="image/*" className="hidden" onChange={handlePhotoUpload}/>
          <button
            onClick={() => photoInputRef.current?.click()}
            disabled={photoUploading}
            title="Change your photo" aria-label="Change your photo"
            className="absolute -bottom-1 -right-1 w-7 h-7 rounded-full flex items-center justify-center transition-opacity hover:opacity-80 disabled:opacity-50"
            style={{ background: 'var(--accent-500)', color: '#fff', border: '2px solid var(--bg-card)' }}>
            {photoUploading ? <RefreshCw size={12} className="animate-spin"/> : <Camera size={12}/>}
          </button>
        </div>
        <div className="min-w-0 flex-1">
          <h1 className="font-display text-xl font-bold truncate" style={{ color: 'var(--text-primary)' }}>
            {profile?.display_name || profile?.username}
          </h1>
          <p className="text-sm truncate" style={{ color: 'var(--text-tertiary)' }}>
            @{profile?.username} · {ROLE[profile?.role] || 'Viewer'}
            {profile?.created_at && ` · since ${format(new Date(profile.created_at), 'MMMM yyyy')}`}
          </p>
        </div>
        <button onClick={signOut} className="btn-secondary flex items-center gap-1.5 text-xs px-3 py-1.5 flex-shrink-0">
          <LogOut size={12}/> Sign out
        </button>
      </div>

      <Group title="Your details">
        <div className="card p-4 space-y-4">
          <Field label="Name" hint="Shown on your notes. Leave it blank to use your username.">
            <input className="input w-full" value={displayName} autoComplete="name"
                   onChange={e => setDisplayName(e.target.value)}
                   placeholder={profile?.username}/>
          </Field>
          <Field label="Email" hint="For password resets, and any email alerts you turn on." error={identityErrors.email}>
            <input className="input w-full" type="email" value={email} autoComplete="email"
                   onChange={e => { setEmail(e.target.value); setIdentityErrors({}) }}
                   placeholder="you@example.com"/>
          </Field>
          {detailsChanged && (
            <div className="flex justify-end gap-2">
              <button className="btn-ghost text-sm px-3" onClick={() => { setDisplayName(profile?.display_name || ''); setEmail(profile?.email || ''); setIdentityErrors({}) }}>Cancel</button>
              <button className="btn-primary flex items-center gap-1.5 text-sm" onClick={saveIdentity} disabled={identitySaving}>
                {identitySaving ? <RefreshCw size={13} className="animate-spin"/> : <Save size={13}/>} Save
              </button>
            </div>
          )}
        </div>
        <Section id="me:password" fallbackOpen={false} icon={Lock} title="Change password">
          <Field label="Current password" error={pwErrors.currentPw}>
            <PwInput value={currentPw} autoComplete="current-password" onChange={v => { setCurrentPw(v); setPwErrors({}) }}/>
          </Field>
          <Field label="New password" error={pwErrors.newPw} hint="At least 6 characters">
            <PwInput value={newPw} autoComplete="new-password" onChange={v => { setNewPw(v); setPwErrors({}) }}/>
          </Field>
          <Field label="New password again" error={pwErrors.confirmPw}>
            <PwInput value={confirmPw} autoComplete="new-password" onChange={v => { setConfirmPw(v); setPwErrors(p => ({ ...p, confirmPw: undefined })) }}/>
          </Field>
          <div className="flex justify-end">
            <button className="btn-primary flex items-center gap-1.5 text-sm" onClick={savePassword} disabled={pwSaving || !newPw}>
              {pwSaving ? <RefreshCw size={13} className="animate-spin"/> : <Lock size={13}/>} Change password
            </button>
          </div>
        </Section>
      </Group>

      <Group title="Your settings">
        <div className="card px-4">
          <LinkRow first icon={Bell} title="Notifications" text="Push, email and the birds you're watching for" onClick={() => navigate('/settings?tab=mine')}/>
          <LinkRow icon={Palette} title="Look and language" text="Theme, bird names and the Dashboard's layout" onClick={() => navigate('/settings?tab=appearance')}/>
        </div>
        {isApp() && <HapticsSection/>}
        {hasServerPicker() && <ServerSection/>}
        {canSubmit && (
          <Section id="me:inaturalist" fallbackOpen={false} icon={Leaf} title="iNaturalist">
            <p className="text-xs" style={{ color: 'var(--text-tertiary)', lineHeight: 1.6 }}>
              With a token, the recordings you send to iNaturalist are posted from your account. Without one they
              use the site's. Copy yours from{' '}
              <a href="https://www.inaturalist.org/users/api_token" target="_blank" rel="noreferrer"
                 style={{ color: 'var(--accent-500)' }}>inaturalist.org/users/api_token</a>; it lasts 24 hours.
            </p>
            {inatHasToken && (
              <div className="flex items-center gap-2 text-xs" style={{ color: 'var(--pastel-green)' }}>
                <Check size={13}/> <span className="font-medium">A token is saved</span>
                <button onClick={() => saveInatToken('')} disabled={inatSaving} className="ml-auto underline" style={{ color: 'var(--text-tertiary)' }}>Remove it</button>
              </div>
            )}
            <Field label={inatHasToken ? 'New token' : 'Token'}>
              <div className="flex gap-2">
                <div className="flex-1 min-w-0"><PwInput value={inatToken} onChange={setInatToken} autoComplete="off"/></div>
                <button className="btn-primary text-sm flex-shrink-0" onClick={() => saveInatToken(inatToken)} disabled={inatSaving || !inatToken.trim()}>
                  {inatSaving ? 'Saving…' : 'Save'}
                </button>
              </div>
            </Field>
            <details open={hasOauth}>
              <summary className="text-sm font-medium cursor-pointer" style={{ color: 'var(--text-primary)' }}>Refresh the token for me</summary>
              <div className="space-y-3 mt-3">
                <p className="text-xs" style={{ color: 'var(--text-tertiary)', lineHeight: 1.6 }}>
                  Chirp can fetch a new token every 12 hours with your iNaturalist sign-in. It's steadier with a free{' '}
                  <a href="https://www.inaturalist.org/oauth/applications/new" target="_blank" rel="noreferrer"
                     style={{ color: 'var(--accent-500)' }}>iNaturalist app</a>; any redirect address will do.
                </p>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <Field label="iNaturalist username">
                    <input className="input w-full" autoComplete="off" value={oauthUsername} onChange={e => setOauthUsername(e.target.value)}/>
                  </Field>
                  <Field label="iNaturalist password">
                    <input className="input w-full" type="password" autoComplete="off" placeholder={hasOauth ? 'Saved' : ''}
                           value={oauthPassword} onChange={e => setOauthPassword(e.target.value)}/>
                  </Field>
                  <Field label="App ID (optional)">
                    <input className="input w-full" autoComplete="off" value={oauthClientId} onChange={e => setOauthClientId(e.target.value)}/>
                  </Field>
                  <Field label="App secret (optional)">
                    <input className="input w-full" type="password" autoComplete="off" placeholder={hasOauth ? 'Saved' : ''}
                           value={oauthClientSecret} onChange={e => setOauthClientSecret(e.target.value)}/>
                  </Field>
                </div>
                <div className="flex items-center gap-3 flex-wrap">
                  <button className="btn-primary text-sm" onClick={saveOauth} disabled={oauthSaving}>{oauthSaving ? 'Saving…' : 'Save sign-in'}</button>
                  <InatRefreshInline/>
                </div>
              </div>
            </details>
          </Section>
        )}
      </Group>

      <Group title="Chirp in other places">
        <AppsCard/>
      </Group>

      <Group title="Help">
        <div className="card px-4">
          <LinkRow first icon={BookOpen} title="Getting started" text="Setting up a station, connecting other services, settings worth changing" onClick={() => navigate('/tutorial')}/>
        </div>
        <FeedbackSection isAdmin={!profile?.role || profile.role === 'admin'}/>
        <BlockedPeopleSection/>
      </Group>

      <Group title="Leaving"><DeleteAccountSection/></Group>

      {profile?.last_login && (
        <p className="text-xs px-1 pb-2" style={{ color: 'var(--text-tertiary)' }}>
          Last sign-in {format(new Date(profile.last_login), "MMMM d, yyyy 'at' h:mm a")}
        </p>
      )}
    </div>
  )
}
