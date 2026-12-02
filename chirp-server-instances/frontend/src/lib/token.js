// Sign-in token storage, shared by the main app (lib/api.js) and Chirp Lite
// (src/lite) so one sign-in works for both.
const TOKEN_KEY = 'chirp_token'

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (t) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => {
    localStorage.removeItem(TOKEN_KEY)
    // The Dashboard's saved copies (lib/lastCopy.js) belong to whoever was signed in.
    try {
      for (const k of Object.keys(localStorage)) if (k.startsWith('chirp-last:')) localStorage.removeItem(k)
    } catch { /* nothing to clear */ }
  },
  // Multi-instance addition (see ARCHITECTURE.md): reads the
  // active_instance_id claim straight out of the stored JWT's own
  // payload, client-side. Deliberately NOT verified here — only the
  // server's own verification (on every real request) matters for
  // security; this is purely a UI-routing signal ("do we need to show
  // the instance picker before calling anything instance-scoped"), and
  // a tampered value here can't grant access to anything real, since
  // the server independently re-decodes and re-verifies its own copy
  // on every request regardless of what the client thinks it says.
  getActiveInstanceId: () => tokenStore.claims()?.active_instance_id || null,
  // The token's unverified payload, for UI only (as above).
  claims: () => {
    const token = tokenStore.get()
    if (!token) return null
    try {
      return JSON.parse(atob(token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')))
    } catch {
      return null
    }
  },
  // Signed in through "Try the demo" (api/auth.py): read-only.
  isDemo: () => tokenStore.claims()?.scope === 'demo',
}

// Appends the current auth token as a ?token= query param — for the
// handful of cases where the browser itself makes the request (a plain
// <img>/<audio> src) and can never attach a custom Authorization
// header no matter how the surrounding React code is written. Every
// spectrogram, waveform, and audio-playback URL needs this; a normal
// api.*() call above does NOT, since fetch() already attaches the real
// header — adding this there too wouldn't break anything, but doing it
// only where actually needed keeps the token out of server logs/proxy
// history for the far more common case of a real API call.
// Only this server's own files get the sign-in: a photo from iNaturalist,
// Wikipedia or any other site must never carry it in its address.
function isOwnServer(path) {
  if (path.startsWith('/') && !path.startsWith('//')) return true
  try { return new URL(path, window.location.href).origin === window.location.origin } catch { return false }
}

// iNaturalist's "original" photos run to 2048 px and about 1 MB; its
// 1024 px "large" copy (about 300 KB) is plenty for cards and headers. The
// full-screen photo view uses the address as is.
const INAT_ORIGINAL = /^(https:\/\/(?:static\.inaturalist\.org|inaturalist-open-data\.s3\.amazonaws\.com)\/photos\/\d+\/)original(\.\w+)$/i
export function displayPhoto(url) {
  const m = typeof url === 'string' && url.match(INAT_ORIGINAL)
  return m ? `${m[1]}large${m[2]}` : url
}

export function mediaUrl(path) {
  if (!path) return path
  path = displayPhoto(path)
  const token = tokenStore.get()
  if (!token || !isOwnServer(path)) return path
  const sep = path.includes('?') ? '&' : '?'
  return `${path}${sep}token=${encodeURIComponent(token)}`
}
