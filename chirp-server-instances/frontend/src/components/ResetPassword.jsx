import { useEffect, useState } from 'react'
import { Eye, EyeOff, CheckCircle2 } from 'lucide-react'
import ChirpLogo from './ChirpLogo'
import { api } from '../lib/api'

// /reset-password?token=… — the link a global admin emails from Global
// Admin → Users. Works once, for 24 hours (services/password_reset.py).
export default function ResetPassword() {
  const token = new URLSearchParams(window.location.search).get('token') || ''
  const [info, setInfo] = useState(null)
  const [error, setError] = useState(null)
  const [pw, setPw] = useState('')
  const [pw2, setPw2] = useState('')
  const [show, setShow] = useState(false)
  const [busy, setBusy] = useState(false)
  const [done, setDone] = useState(false)

  useEffect(() => {
    if (!token) { setError('This link is missing its code. Open it from the email again.'); return }
    api.auth.resetCheck(token).then(setInfo).catch(e => setError(e.message))
  }, [token])

  const submit = async (e) => {
    e.preventDefault()
    if (pw !== pw2) { setError("The two passwords don't match."); return }
    setBusy(true); setError(null)
    try { await api.auth.resetPassword(token, pw); setDone(true) } catch (err) { setError(err.message) } finally { setBusy(false) }
  }

  return (
    <div className="min-h-screen flex items-center justify-center p-4" style={{ background: 'var(--bg-base)' }}>
      <div className="fixed inset-0 pointer-events-none" style={{ background: 'var(--gradient-hero)' }}/>
      <div className="w-full max-w-sm relative z-10">
        <div className="text-center mb-8">
          <div className="flex justify-center mb-4"><ChirpLogo size={56}/></div>
          <h1 className="font-display text-3xl font-bold" style={{ color: 'var(--text-primary)' }}>Choose a new password</h1>
          {info && <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>for <b>{info.username}</b></p>}
        </div>
        <div className="card-glass p-7">
          {done ? (
            <div className="text-center space-y-4">
              <CheckCircle2 size={36} className="mx-auto" style={{ color: 'var(--pastel-green)' }}/>
              <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>Password changed. Sign in with the new one.</p>
              <a href="/login" className="btn-primary inline-block w-full">Sign in</a>
            </div>
          ) : info ? (
            <form onSubmit={submit} className="space-y-4">
              {[['New password', pw, setPw, true], ['Again', pw2, setPw2, false]].map(([label, v, set, first]) => (
                <div key={label}>
                  <label className="block text-sm font-medium mb-1.5" style={{ color: 'var(--text-secondary)' }}>{label}</label>
                  <div className="relative">
                    <input className="input" type={show ? 'text' : 'password'} value={v} onChange={e => set(e.target.value)}
                           minLength={info.min_length} required autoFocus={first} autoComplete="new-password"
                           autoCapitalize="none" autoCorrect="off" spellCheck={false}/>
                    {first && (
                      <button type="button" onClick={() => setShow(s => !s)} tabIndex={-1} aria-label={show ? 'Hide password' : 'Show password'}
                              className="absolute right-3 top-1/2 -translate-y-1/2" style={{ color: 'var(--text-tertiary)' }}>
                        {show ? <EyeOff size={15}/> : <Eye size={15}/>}
                      </button>
                    )}
                  </div>
                </div>
              ))}
              <p className="text-xs" style={{ color: 'var(--text-tertiary)' }}>At least {info.min_length} characters.</p>
              {error && <p className="text-sm" style={{ color: 'var(--pastel-red)' }}>{error}</p>}
              <button className="btn-primary w-full" disabled={busy}>{busy ? 'Saving…' : 'Save password'}</button>
            </form>
          ) : error ? (
            <div className="space-y-4 text-center">
              <p className="text-sm" style={{ color: 'var(--pastel-red)' }}>{error}</p>
              <a href="/login" className="btn-secondary inline-block w-full">Go to sign in</a>
            </div>
          ) : <div className="h-24 skeleton rounded-xl"/>}
        </div>
      </div>
    </div>
  )
}
