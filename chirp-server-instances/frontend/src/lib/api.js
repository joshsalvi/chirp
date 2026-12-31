// Chirp API client
import { note } from './diagLog'
import { saveUrl } from './download'
import { hapticEvent } from './haptics'
const BASE = '/api/v1'

// Extracts a readable error message from a parsed JSON error body's
// `detail` field. FastAPI's own automatic validation errors shape
// `detail` as an ARRAY of {loc, msg, type} objects, not a string —
// every raw-XHR/fetch upload path below used to do `detail || fallback`
// and hand the result straight to `new Error(...)`, which silently
// stringifies a non-string via JS's default object-to-string coercion,
// producing the literal text "[object Object]" in the UI instead of
// the actual validation message. request()'s own error handling
// already guards against this (only trusts `detail` when it's already
// a string) — but that guard lives in request() alone, and the several
// upload endpoints below bypass request() entirely (a multipart body
// needs the browser's own Content-Type boundary, not request()'s
// hardcoded application/json), so each grew its own copy of the same
// unguarded pattern independently. This is the one shared fix for all
// of them, extracting each validation error's own message instead of
// just falling back to a generic one.
function extractErrorDetail(detail, fallback) {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    const msgs = detail.map(e => {
      if (typeof e === 'string') return e
      const loc = Array.isArray(e?.loc) ? e.loc.filter(x => x !== 'body').join('.') : ''
      return loc ? `${loc}: ${e?.msg || 'invalid value'}` : (e?.msg || 'invalid value')
    })
    return msgs.length ? msgs.join('; ') : fallback
  }
  if (detail && typeof detail === 'object' && typeof detail.msg === 'string') return detail.msg
  return fallback
}

import { tokenStore, mediaUrl } from './token'
export { tokenStore, mediaUrl }

// ── GET cache ────────────────────────────────────────────────────────────────
// Makes going back to a page you just left instant (the iOS tab bar mostly).
// - Identical GETs in flight at once share one network request.
// - A page opened within NAV_WINDOW_MS of a route change gets a response
//   younger than CACHE_TTL_MS from memory. Later calls (polling, refresh
//   buttons, WebSocket-driven reloads) always go to the network.
// - Any write (non-GET), a new detection, a notification or a settings save
//   empties the cache.
const CACHE_TTL_MS = 120_000
const LIVE_TTL_MS = 30_000   // for what changes without telling the app
const LIVE = /^\/(devices|stations|bridges|diagnostics|logs|settings\/(deleted|empty)|recordings\/storage)/
const NAV_WINDOW_MS = 1500
const getCache = new Map()   // key → { at, data }
const inflight = new Map()   // key → Promise
let navAt = 0
let navRoute = null

export function markNavigation(route) { navAt = Date.now(); navRoute = route || null }
export function clearApiCache() { getCache.clear() }

if (typeof window !== 'undefined') {
  for (const ev of ['chirp-new-detection', 'chirp-notification', 'chirp-settings-saved']) {
    window.addEventListener(ev, clearApiCache)
  }
}

// POSTs that record or warm something but change no data a page shows.
const KEEPS_CACHE = /^\/(auth\/activity\/ping|auth\/logout|recordings\/ai-warm|diagnostics\/client|push\/(register|unregister|test)-native)\b/

const keyFor = path => `${tokenStore.get() || ''}|${path}`
const fresh = (hit, path) => !!hit && Date.now() - hit.at < (LIVE.test(path) ? LIVE_TTL_MS : CACHE_TTL_MS)

function cachedGet(path, load) {
  const key = keyFor(path)
  const copy = d => (d == null ? d : structuredClone(d))
  const hit = getCache.get(key)
  if (Date.now() - navAt < NAV_WINDOW_MS) remember(path)
  if (fresh(hit, path) && Date.now() - navAt < NAV_WINDOW_MS) {
    return Promise.resolve(copy(hit.data))
  }
  if (inflight.has(key)) return inflight.get(key).then(copy)
  const p = load()
    .then(data => { if (data != null) getCache.set(key, { at: Date.now(), data }); return data })
    .finally(() => inflight.delete(key))
  inflight.set(key, p)
  return p.then(copy)
}

// ── Reading ahead ────────────────────────────────────────────────────────────
// The app remembers what each main page asks the server for when it opens,
// and asks for it a little early: as soon as a finger or pointer goes down
// on a link to that page, and in quiet moments for the tabs. The page then
// finds its data in the cache above.
const READS_KEY = 'chirp_page_reads'
const TABS = ['/', '/recordings', '/library', '/regional']
const READ_AHEAD = /^\/(|recordings|library|regional|statistics|notifications|devices|journal|night-calls|digest|notes|watched|settings)$/
let pageReads = {}
try { pageReads = JSON.parse(localStorage.getItem(READS_KEY) || '{}') || {} } catch {}

function remember(path) {
  if (!navRoute || !READ_AHEAD.test(navRoute) || /[?&](start|end|date)=/.test(path)) return
  const seen = pageReads[navRoute] || []
  if (seen[0] === path) return
  pageReads[navRoute] = [path, ...seen.filter(p => p !== path)].slice(0, 8)
  clearTimeout(remember.t)
  remember.t = setTimeout(() => { try { localStorage.setItem(READS_KEY, JSON.stringify(pageReads)) } catch {} }, 1000)
}

export function readAhead(route) {
  if (!tokenStore.get() && !pageReads[route]) return
  for (const path of pageReads[route] || []) {
    const key = keyFor(path)
    if (inflight.has(key) || fresh(getCache.get(key), path)) continue
    const list = path.match(/^\/recordings\?(.*)#list$/)
    cachedGet(path, () => (list ? api.recordings._list(list[1]) : sendRequest(path))).catch(() => {})
  }
}

// Asks for the tabs' data one page at a time, only while someone is using the app.
let touchedAt = Date.now()
let aheadTimer = null
function readTabsAhead(wait) {
  clearTimeout(aheadTimer)
  if (navigator.connection?.saveData) return
  let i = 0
  const next = () => {
    if (document.hidden || Date.now() - touchedAt > 120_000 || i >= TABS.length) return
    if (TABS[i] !== window.location.pathname) readAhead(TABS[i])
    i++
    aheadTimer = setTimeout(next, 250)
  }
  aheadTimer = setTimeout(next, wait)
}

if (typeof window !== 'undefined') {
  window.addEventListener('pointerdown', e => {
    touchedAt = Date.now()
    const link = e.target.closest?.('a[href^="/"], [data-to]')
    const to = link && (link.getAttribute('href') || link.dataset.to).split(/[?#]/)[0]
    if (to && READ_AHEAD.test(to)) readAhead(to)
  }, { capture: true, passive: true })
  window.addEventListener('load', () => readTabsAhead(3000))
  window.addEventListener('chirp-new-detection', () => readTabsAhead(2500))
}

async function request(path, options = {}) {
  const method = (options.method || 'GET').toUpperCase()
  if (method !== 'GET') {
    if (KEEPS_CACHE.test(path)) return sendRequest(path, options)
    clearApiCache()
    return sendRequest(path, options).catch(e => { hapticEvent('error'); throw e })
  }
  return cachedGet(path, () => sendRequest(path, options))
}

async function sendRequest(path, options = {}) {
  try {
    return await sendRequestOnce(path, options)
  } catch (e) {
    // Kept for the diagnostics export (lib/diagLog.js); path only, no body.
    if (e?.message !== 'Not authenticated') note('api', `${(options.method || 'GET').toUpperCase()} ${path.split('?')[0]}: ${e?.status ? `HTTP ${e.status} ` : ''}${e?.message || e}`)
    throw e
  }
}

// Pages that work signed out: a 401 there must not bounce to /login.
const SIGNED_OUT_PAGES = ['/login', '/reset-password']

async function sendRequestOnce(path, options = {}) {
  const token = tokenStore.get()
  const headers = { 'Content-Type': 'application/json', ...options.headers }
  if (token) headers['Authorization'] = 'Bearer ' + token

  const res = await fetch(`${BASE}${path}`, { ...options, headers })

  if (res.status === 401) {
    tokenStore.clear()
    // Redirect to login only if not already there
    if (!SIGNED_OUT_PAGES.includes(window.location.pathname)) {
      window.location.href = '/login'
    }
    throw new Error('Not authenticated')
  }

  if (!res.ok) {
    // This used to do `const err = await res.text()` and throw that raw
    // body verbatim as the error message — fine for a normal JSON
    // {"detail": "..."} error, but a non-JSON error response (a
    // proxy/CDN's own HTML error page for a 502/504, for example) got
    // dumped whole, sometimes several KB of raw HTML, directly into a
    // UI element expecting a short message. Now checks the content-type
    // and only trusts a parsed JSON `detail` field for the message shown
    // to the user; anything else collapses to a short, safe, generic
    // message instead.
    const ct = res.headers.get('content-type') || ''
    let message = `Request failed (HTTP ${res.status})`
    if (ct.includes('application/json')) {
      try {
        const body = await res.json()
        if (body && typeof body.detail === 'string') message = body.detail
        else if (body && typeof body === 'string') message = body
      } catch (e) { /* malformed JSON despite the content-type header — keep the generic message */ }
    }
    // Defensive cap regardless of source — a legitimate but very long
    // JSON `detail` string shouldn't be able to do this either.
    if (message.length > 500) message = message.slice(0, 500) + '…'
    const err = new Error(message)
    // Attach the real status code so callers can distinguish error types
    // reliably (e.g. 403 vs 404 vs 500) instead of string-matching on
    // message text, which breaks the moment a backend's own detail
    // message doesn't happen to mention the status code anywhere in it
    // — confirmed directly: GlobalAdmin.jsx's own forbidden-page check
    // silently never triggered for exactly this reason, since a 403's
    // detail is "Global admin access required", not anything containing
    // the digits "403".
    err.status = res.status
    throw err
  }
  // 204 No Content (DELETE, etc.) — no body to parse
  if (res.status === 204 || res.headers.get('content-length') === '0') return null
  const ct = res.headers.get('content-type') || ''
  if (!ct.includes('application/json')) return null
  return res.json()
}

// For modules outside this file that call their own endpoints (src/website).
export const apiRequest = (path, options) => request(path, options)

// Multipart (files) and file downloads that need the sign-in header.
async function sendForm(path, fd, method = 'POST') {
  const token = tokenStore.get()
  const res = await fetch(`${BASE}${path}`, { method, body: fd, headers: token ? { Authorization: 'Bearer ' + token } : {} })
  let j = null
  try { j = await res.json() } catch { /* empty */ }
  if (!res.ok) throw new Error((j && (typeof j.detail === 'string' ? j.detail : j.error)) || `HTTP ${res.status}`)
  return j
}
async function getBlob(path) {
  const token = tokenStore.get()
  const res = await fetch(`${BASE}${path}`, { headers: token ? { Authorization: 'Bearer ' + token } : {} })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return res.blob()
}

export const api = {
  health: () => request('/health'),

  // Multi-instance addition (see ARCHITECTURE.md) — registry-level
  // actions, work regardless of whether an instance is currently active.
  instances: {
    list: () => request('/instances'),
    // Where new locations need approval this returns { pending: true, request }
    // and no token; the request then shows on the location screen.
    create: async (body) => {
      const data = await request('/instances/create', { method: 'POST', body: JSON.stringify(body) })
      if (data.access_token) tokenStore.set(data.access_token)
      return data
    },
    requests: () => request('/instances/requests'),
    cancelRequest: (id) => request(`/instances/requests/${id}`, { method: 'DELETE' }),
    join: async (body) => {
      const data = await request('/instances/join', { method: 'POST', body: JSON.stringify(body) })
      tokenStore.set(data.access_token)
      return data
    },
    switch: async (instanceId) => {
      const data = await request('/instances/switch', { method: 'POST', body: JSON.stringify({ instance_id: instanceId }) })
      tokenStore.set(data.access_token)
      return data
    },
    // FormData upload, not JSON — same reasoning as settings.backup.restore()
    // above: request()'s own unconditional Content-Type: application/json
    // header would break the multipart boundary the browser needs to set
    // itself for a real file upload.
    import: async (formData) => {
      const token = localStorage.getItem('chirp_token')
      clearApiCache()
      const res = await fetch(`${BASE}/instances/import`, {
        method: 'POST',
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        body: formData,
      })
      if (!res.ok) {
        const e = await res.json().catch(() => ({}))
        throw new Error(e.detail || `HTTP ${res.status}`)
      }
      const data = await res.json()
      tokenStore.set(data.access_token)
      return data
    },
  },

  // Global admin panel — server-wide management, gated by is_global_admin
  // on the caller's own GlobalUser row (see app/api/admin_panel.py).
  admin: {
    overview: () => request('/admin/overview'),
    instances: () => request('/admin/instances'),
    usage: () => request('/admin/usage'),
    instanceMembers: (instanceId) => request(`/admin/instances/${instanceId}/members`),
    addMember: (instanceId, body) => request(`/admin/instances/${instanceId}/members`, { method: 'POST', body: JSON.stringify(body) }),
    updateMembershipRole: (membershipId, role) => request(`/admin/memberships/${membershipId}`, { method: 'PATCH', body: JSON.stringify({ role }) }),
    removeMembership: (membershipId) => request(`/admin/memberships/${membershipId}`, { method: 'DELETE' }),
    deleteInstance: (instanceId) => request(`/admin/instances/${instanceId}`, { method: 'DELETE' }),
    users: () => request('/admin/users'),
    updateUser: (userId, body) => request(`/admin/users/${userId}`, { method: 'PATCH', body: JSON.stringify(body) }),
    resetUserPassword: (userId, sendEmail = true) => request(`/admin/users/${userId}/reset-password`, { method: 'POST', body: JSON.stringify({ send_email: sendEmail }) }),
    userDeleteCheck: (userId) => request(`/admin/users/${userId}/delete-check`),
    deleteUser: (userId) => request(`/admin/users/${userId}`, { method: 'DELETE' }),
    tailscaleStatus: () => request('/admin/tailscale-status'),
    tailscaleConfig: (body) => request('/admin/tailscale-config', { method: 'POST', body: JSON.stringify(body) }),
    headscaleNodes: () => request('/admin/headscale-nodes'),
    headscaleBasicAuth: () => request('/admin/headscale-basic-auth'),
    saveHeadscaleBasicAuth: (body) => request('/admin/headscale-basic-auth', { method: 'POST', body: JSON.stringify(body) }),
    instanceDiagnostics: (instanceId, mode = 'full') => request(`/admin/instances/${instanceId}/diagnostics?mode=${mode}`),
    supportMessages: () => request('/admin/support'),
    supportList: (p = {}) => request(`/admin/support?${new URLSearchParams(p)}`),
    supportStats: () => request('/admin/support/stats'),
    supportThread: (id) => request(`/admin/support/${id}`),
    supportReply: (id, fd) => sendForm(`/admin/support/${id}/reply`, fd),
    supportStatus: (id, status) => request(`/admin/support/${id}`, { method: 'PATCH', body: JSON.stringify({ status }) }),
    supportDelete: (id, purge = false) => request(`/admin/support/${id}${purge ? '?purge=1' : ''}`, { method: 'DELETE' }),
    supportFile: (id, fid) => getBlob(`/admin/support/${id}/files/${fid}`),
    markSupportMessage: (id, done) => request(`/admin/support/${id}`, { method: 'PATCH', body: JSON.stringify({ done }) }),
    deleteSupportMessage: (id) => request(`/admin/support/${id}`, { method: 'DELETE' }),
  },

  support: {
    send: (body) => request('/support', { method: 'POST', body: JSON.stringify(body) }),
    start: (fd) => sendForm('/support/threads', fd),
    thread: (id, token) => request(`/support/threads/${id}?token=${encodeURIComponent(token)}`),
    answer: (id, fd) => sendForm(`/support/threads/${id}/messages`, fd),
    file: (id, fid, token) => getBlob(`/support/threads/${id}/files/${fid}?token=${encodeURIComponent(token)}`),
    diagnostics: () => request('/support/diagnostics'),
  },

  notifications: {
    list:    (limit = 100) => request(`/notifications?limit=${limit}`),
    unread:  () => request('/notifications/unread'),
    readAll: () => request('/notifications/read-all', { method: 'POST' }),
    read:    (id) => request(`/notifications/${id}/read`, { method: 'POST' }),
    clear:   () => request('/notifications', { method: 'DELETE' }),
    remove:  (id) => request(`/notifications/${id}`, { method: 'DELETE' }),
    prefs:   () => request('/notifications/prefs'),
    putPrefs: (body) => request('/notifications/prefs', { method: 'PUT', body: JSON.stringify(body) }),
    addWatch: (common_name, mode) => request('/notifications/watches', { method: 'POST', body: JSON.stringify({ common_name, mode }) }),
    updateWatch: (id, mode) => request(`/notifications/watches/${id}`, { method: 'PUT', body: JSON.stringify({ mode }) }),
    deleteWatch: (id) => request(`/notifications/watches/${id}`, { method: 'DELETE' }),
    watchedDay: (date) => request(`/notifications/watches/day${date ? `?date=${date}` : ''}`),
  },
  push: {
    vapidPublicKey: () => request('/push/vapid-public-key'),
    subscribe: (body) => request('/push/subscribe', { method: 'POST', body: JSON.stringify(body) }),
    unsubscribe: (endpoint) => request('/push/unsubscribe', { method: 'POST', body: JSON.stringify({ endpoint }) }),
    status: (endpoint) => request(`/push/status${endpoint ? '?endpoint=' + encodeURIComponent(endpoint) : ''}`),
    test: (endpoint) => request('/push/test', { method: 'POST', body: JSON.stringify({ endpoint }) }),
    // Native (APNs) counterpart to subscribe/unsubscribe above, for the
    // Capacitor app rather than the PWA — see App.jsx's push
    // registration effect and services/apns_push.py for the full path
    // this feeds into.
    registerNative: (deviceToken) => {
      try { localStorage.setItem('chirp_native_push_token', deviceToken) } catch {}   // native PUSH_TOKEN_KEY, for openServerPicker
      return request('/push/register-native', { method: 'POST', body: JSON.stringify({ device_token: deviceToken }) })
    },
    testNative: () => request('/push/test-native', { method: 'POST' }),
    unregisterNative: (deviceToken) => request('/push/unregister-native', { method: 'POST', body: JSON.stringify({ device_token: deviceToken }) }),
  },

  // Reporting and blocking notes (api/moderation.py)
  moderation: {
    report:  (commentId, reason) => request('/moderation/report', { method: 'POST', body: JSON.stringify({ comment_id: commentId, reason }) }),
    blocks:  () => request('/moderation/blocks'),
    block:   (author) => request('/moderation/blocks', { method: 'POST', body: JSON.stringify({ author }) }),
    unblock: (author) => request(`/moderation/blocks/${encodeURIComponent(author)}`, { method: 'DELETE' }),
  },

  recordings: {
    aiRecheck: (id) => request(`/recordings/${id}/ai-recheck`, { method: 'POST' }),
    aiWarm: () => request(`/recordings/ai-warm`, { method: 'POST' }),
    list: (params = {}) => {
      const qs = new URLSearchParams(params).toString()
      return cachedGet(`/recordings?${qs}#list`, () => api.recordings._list(qs))
    },
    _list: async (qs) => {
      const token = localStorage.getItem('chirp_token')
      const headers = token ? { Authorization: `Bearer ${token}` } : {}
      const res = await fetch(`${BASE}/recordings${qs ? '?' + qs : ''}`, { headers })
      if (res.status === 401) {
        // Same handling as the shared request() helper — without this,
        // an expired/invalid token caused every subsequent list() call
        // (e.g. clicking a different page-size button) to silently fail
        // with no redirect and no token clearing, while the calling
        // component's error handling (RecordingsList.jsx's .catch(() =>
        // {})) swallowed the failure completely. The visible symptom was
        // the page looking "stuck" on whatever had last loaded
        // successfully, regardless of what the person clicked afterward,
        // with nothing telling them they'd been logged out.
        tokenStore.clear()
        if (!SIGNED_OUT_PAGES.includes(window.location.pathname)) {
          window.location.href = '/login'
        }
        throw new Error('Not authenticated')
      }
      if (!res.ok) { const e = await res.json().catch(() => ({})); throw new Error(e.detail || `HTTP ${res.status}`) }
      const data = await res.json()
      const total = res.headers.get('X-Total-Count')
      return { items: data, total: total ? parseInt(total, 10) : null }
    },
    get: (id) => request(`/recordings/${id}`),
    haikuboxList: async (params = {}) => {
      const qs = new URLSearchParams(params).toString()
      const token = localStorage.getItem('chirp_token')
      const headers = token ? { Authorization: `Bearer ${token}` } : {}
      const res = await fetch(`${BASE}/recordings/haikubox${qs ? '?' + qs : ''}`, { headers })
      if (res.status === 401) {
        // Same fix as recordings.list() above — see that comment for the
        // full explanation of why this matters.
        tokenStore.clear()
        if (!SIGNED_OUT_PAGES.includes(window.location.pathname)) {
          window.location.href = '/login'
        }
        throw new Error('Not authenticated')
      }
      if (!res.ok) { const e = await res.json().catch(() => ({})); throw new Error(e.detail || `HTTP ${res.status}`) }
      const data = await res.json()
      const total = res.headers.get('X-Total-Count')
      return { items: data, total: total ? parseInt(total, 10) : null }
    },
    haikuboxSummary: () => request('/recordings/haikubox/summary'),
    stats: (period = '24h') => request(`/recordings/stats?period=${period}`),
    dashboardSummary: () => request('/recordings/statistics/dashboard-summary'),
    yardPulse: () => request('/recordings/statistics/yard-pulse'),
    dailyJournal: () => request('/recordings/statistics/daily-journal'),
    // Today at a glance for the Standard dashboard (the same data Chirp Lite's Today uses).
    today: () => request('/lite/today'),
    // Loudness bars, where each bird was identified, and its call marks (SongLine).
    songline: (id, bird) => request(`/lite/recording/${encodeURIComponent(id)}/songline${bird ? '?bird=' + encodeURIComponent(bird) : ''}`),
    digest:       (date) => request(`/recordings/statistics/digest${date ? `?date=${date}` : ''}`),
    regenerateDailyJournal: () => request('/recordings/statistics/daily-journal/regenerate', { method: 'POST' }),
    weeklyJournal: () => request('/recordings/statistics/weekly-journal'),
    regenerateWeeklyJournal: () => request('/recordings/statistics/weekly-journal/regenerate', { method: 'POST' }),
    diversityTrend: (window = '12') => request(`/recordings/statistics/diversity-trend?window=${window}`),
    speciesStreaks: () => request('/recordings/statistics/species-streaks'),
    batActivity: (nights = 30) => request(`/recordings/statistics/bat-activity?nights=${nights}`),
    audioUrl: (id) => mediaUrl(`${BASE}/recordings/${id}/audio`),
    audioEnhancedUrl: (id) => mediaUrl(`${BASE}/recordings/${id}/audio/enhanced`),
    audioRumbleRemovedUrl: (id, hz) => mediaUrl(`${BASE}/recordings/${id}/audio/rumble-removed${hz != null ? `?hz=${hz}` : ''}`),
    audioRumbleRemovedEnhancedUrl: (id, hz) => mediaUrl(`${BASE}/recordings/${id}/audio/rumble-removed-enhanced${hz != null ? `?hz=${hz}` : ''}`),
    audioDewobbledUrl: (id) => mediaUrl(`${BASE}/recordings/${id}/audio/dewobbled`),
    audioDewobbledEnhancedUrl: (id) => mediaUrl(`${BASE}/recordings/${id}/audio/dewobbled-enhanced`),
    audioAiEnhancedUrl: (id) => mediaUrl(`${BASE}/recordings/${id}/audio/ai-enhanced`),
    clipAiEnhancedUrl: (rId, dId) => mediaUrl(`${BASE}/recordings/${rId}/clip/${dId}/ai-enhanced`),
    spectrogramUrl: (id) => mediaUrl(`${BASE}/recordings/${id}/spectrogram`),
    clipUrl: (rId, dId) => mediaUrl(`${BASE}/recordings/${rId}/clip/${dId}`),
    clipEnhancedUrl: (rId, dId) => mediaUrl(`${BASE}/recordings/${rId}/clip/${dId}/enhanced`),
    clipRumbleRemovedUrl: (rId, dId) => mediaUrl(`${BASE}/recordings/${rId}/clip/${dId}/rumble-removed`),
    clipCleanUrl: (rId, dId) => mediaUrl(`${BASE}/recordings/${rId}/clip/${dId}/rumble-removed?nr=true`),
    waveform: (id, points = 200) => request(`/recordings/${id}/waveform?points=${points}`),
    upload: async (fileOrFormData, onProgress) => {
      // Accept either a File object or a pre-built FormData
      const fd = (fileOrFormData instanceof FormData)
        ? fileOrFormData
        : (() => { const f = new FormData(); f.append('file', fileOrFormData); return f })()
      const token = tokenStore.get()
      // Reported directly, confirmed by ruling out everything else first
      // (Cloudflare, the tunnel, multi-tenancy, VPN/Private Relay — all
      // real things worth checking, none of them it): this was
      // XMLHttpRequest, which has a genuine, documented WebKit bug where
      // Safari can silently send an EMPTY body for a FormData containing
      // a File object — arrives with a correctly-formed multipart
      // Content-Type/boundary but zero bytes behind it, which is exactly
      // "file: Field required" with Content-Length: 0. Confirmed by
      // elimination: fails in Safari on iOS, works in Chrome on iOS
      // (shares Safari's rendering engine but not its full networking
      // stack) and in Safari on macOS. fetch() does not have this bug.
      // Costs the upload progress percentage (fetch has no equivalent to
      // xhr.upload.onprogress) — onProgress is now called with 0 then 1
      // instead of granular updates; a real upload actually completing
      // is a large enough improvement over one that silently never does
      // to be worth that trade.
      if (onProgress) onProgress(0)
      let res
      try {
        clearApiCache()
        res = await fetch(`${BASE}/recordings/upload-manual`, {
          method: 'POST',
          headers: token ? { 'Authorization': 'Bearer ' + token } : {},
          body: fd,
        })
      } catch (e) {
        throw new Error('Can’t reach the server')
      }
      // 100, not 1 — ManualUpload.jsx renders this directly as `${progress}%`
      // (a 0-100 scale). The XHR version this replaced called back with
      // e.loaded / e.total (a 0-1 fraction) — a real, separate, pre-existing
      // bug that made the progress bar sit visibly stuck under 1% for the
      // entire upload regardless of actual progress, only reaching 100 when
      // ManualUpload.jsx's own "processing" transition set it explicitly
      // afterward. Fixed while already here rather than carried forward.
      if (onProgress) onProgress(100)
      if (res.status < 300) {
        try { return await res.json() }
        catch { throw new Error('Invalid response') }
      }
      let msg = await res.text()
      try { msg = extractErrorDetail(JSON.parse(msg)?.detail, msg) } catch {}
      throw new Error(msg)
    },
    // days: a number, or null for a link that never expires; omit for the site default.
    share: (id, days) => request(`/recordings/${id}/share`, { method: 'POST',
      body: JSON.stringify(days === undefined ? { default: true } : { days }) }),
    shares: (id) => request(`/recordings/${id}/shares`),
    delete: (id, { deleteFiles=true, hardDelete=true } = {}) => request(`/recordings/${id}?delete_files=${deleteFiles}&hard_delete=${hardDelete}`, { method: 'DELETE' }),
    storageStatus: () => request(`/recordings/storage/status`),
    purgeOrphans: (target, confirm = false) =>
      request(`/recordings/storage/purge-orphans?target=${target}&confirm=${confirm}`, { method: 'POST' }),
    patch: (id, body) => request(`/recordings/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
    edit:  (id, body) => request(`/recordings/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
    reanalyze: (id, { useAiEnhance = false } = {}) => request(`/recordings/${id}/reanalyze${useAiEnhance ? '?use_ai_enhance=true' : ''}`, { method: 'POST' }),
    reanalysisHistory: (id) => request(`/recordings/${id}/reanalysis-history`),
    // BirdNET v3 shadow results next to the main detections (Settings → Experimental)
    shadow: (id) => request(`/recordings/${id}/shadow`),
    undoReanalysis: (id, runId) => request(`/recordings/${id}/reanalysis/${runId}/undo`, { method: 'POST' }),
    archive:   (id) => request(`/recordings/${id}/archive`, { method: 'POST' }),
    unarchive: (id) => request(`/recordings/${id}/unarchive`, { method: 'POST' }),
    // Comments
    comments:      (id) => request(`/recordings/${id}/comments`),
    postComment:   (id, body, author) => request(`/recordings/${id}/comments`, {
      method: 'POST', body: JSON.stringify({ body, author })
    }),
    deleteComment: (id, commentId) => request(`/recordings/${id}/comments/${commentId}`, { method: 'DELETE' }),
    updateComment: (id, commentId, body) => request(`/recordings/${id}/comments/${commentId}`, {
      method: 'PUT', body: JSON.stringify({ body })
    }),
    submitToInat: (id, detectionId, notes, opts = {}) => request(`/recordings/${id}/submit-inaturalist`, {
      method: 'POST', body: JSON.stringify({
        detection_id: detectionId || null,
        notes: notes || '',
        use_enhanced_audio: opts.useEnhancedAudio ?? false,
        include_spectrogram: opts.includeSpectrogram ?? true,
        include_details: opts.includeDetails ?? true,
        include_second_opinion: opts.includeSecondOpinion ?? false,
      })
    }),
    verifyInatToken: () => request('/recordings/settings/inat-verify'),
    postInatComment: (id, commentType = 'second_opinion', body = null) => request(`/recordings/${id}/inaturalist-comment`, {
      method: 'POST', body: JSON.stringify({ comment_type: commentType, body })
    }),
    statistics:      (heatmapLimit = 10, metric = 'detections', excludeBats = true) => request(`/recordings/statistics/full?heatmap_limit=${heatmapLimit}&metric=${metric}&exclude_bats=${excludeBats}`),
  },

  revealKeys: () => request('/settings/reveal-keys'),

  backup: {
    // Real fetch + blob download instead of a bare URL for an <a href>
    // link: the backend's /settings/backup/download endpoint reads the
    // Authorization header directly and isn't on the auth-bypass list for
    // browser-navigated media paths, so a plain anchor click never sent
    // the Bearer token when auth was enabled — the browser would silently
    // download the resulting 403 JSON error body instead of the real
    // backup, with a generic browser-guessed filename (hence the
    // reported "download.json" instead of a real backup file). Using
    // fetch() lets us send the token correctly AND read the server's
    // real filename from Content-Disposition rather than guessing it.
    download: () => saveUrl(`${BASE}/settings/backup/download`, {
      filename: `chirp_backup_${new Date().toISOString().slice(0, 10).replace(/-/g, '')}.db`,
    }),
    restore:  (formData) => {
      const token = localStorage.getItem('chirp_token')
      clearApiCache()
      return fetch(`${BASE}/settings/backup/restore`, {
        method: 'POST',
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        body: formData,
      }).then(async r => {
        if (!r.ok) { const e = await r.json().catch(() => ({})); throw new Error(e.detail || `HTTP ${r.status}`) }
        return r.json()
      })
    },
    // Automatic (scheduled) backups — same auth-header-via-fetch pattern
    // as download() above, for the same reason: these need the Bearer
    // token sent explicitly rather than relying on browser navigation.
    autoList: () => request('/settings/backup/auto/list'),
    autoDownload: (filename) =>
      saveUrl(`${BASE}/settings/backup/auto/download/${encodeURIComponent(filename)}`, { filename }),
    autoRestore: (filename) => {
      const token = localStorage.getItem('chirp_token')
      clearApiCache()
      return fetch(`${BASE}/settings/backup/auto/restore/${encodeURIComponent(filename)}`, {
        method: 'POST',
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      }).then(async r => {
        if (!r.ok) { const e = await r.json().catch(() => ({})); throw new Error(e.detail || `HTTP ${r.status}`) }
        return r.json()
      })
    },
    // Runs one automatic backup immediately (for the caller's own
    // active instance) and reports the real result/error — added so
    // "is automatic backup actually working" can be answered right now
    // instead of waiting for the scheduled hour and checking back
    // tomorrow.
    runNow: () => request('/settings/backup/auto/run-now', { method: 'POST' }),
  },

  birds: {
    list: (params = {}) => {
      const qs = new URLSearchParams(params).toString()
      return request(`/birds${qs ? '?' + qs : ''}`)
    },
    get: (id) => request(`/birds/${id}`),
    regeneratePresenceSummary: (id) => request(`/birds/${id}/presence-summary/regenerate`, { method: 'POST' }),
    lifeList: () => request('/birds/life-list'),
    // Fetch + blob download instead of a bare URL for an <a href> link —
    // same root cause already fixed once for settings.backup.download:
    // these endpoints read the Authorization header directly and aren't on
    // the auth-bypass list for browser-navigated media paths (deliberately
    // not added there either, since a full life-list export is genuine
    // personal data, not a low-sensitivity media file — bypassing auth for
    // it would mean anyone with the URL could download it with no login).
    // A plain anchor click never sent the Bearer token when auth was
    // enabled, so the browser silently downloaded the resulting 401 JSON
    // error body instead of the real export — the downloaded files both
    // contained literally {"detail":"Not authenticated"}.
    exportLifeList: (format) => saveUrl(
      `${BASE}${format === 'csv' ? '/birds/life-list/ebird-export' : '/birds/life-list/json-export'}`,
      { filename: format === 'csv' ? 'chirp_ebird_export.csv' : 'chirp_life_list.json' }),
    regionalLibrary: (params = {}) => {
      const qs = new URLSearchParams(params).toString()
      return request(`/birds/regional-library${qs ? '?' + qs : ''}`)
    },
    refreshRegionalLibrary: () => request('/birds/regional-library/refresh', { method: 'POST' }),
    identifiedBats: () => request('/birds/identified-bats'),
    byLabel: (label) => request(`/birds/by-label/${encodeURIComponent(label)}`),
    ensure: (name) => request(`/birds/ensure/${encodeURIComponent(name)}`, { method: 'POST' }),
    enrich: (id) => request(`/birds/${id}/enrich`, { method: 'POST' }),
    fetchRangeMap: (id, source, force = false) =>
      request(`/birds/${id}/range-map/fetch?source=${encodeURIComponent(source)}${force ? '&force=true' : ''}`, { method: 'POST' }),
    rangeMapStatus: (id) => request(`/birds/${id}/range-map/status`),
    resetRangeMap:  (id) => request(`/birds/${id}/range-map/reset`, { method: 'POST' }),
    photoUrl: (id) => `${BASE}/birds/${id}/photo`,
    userPhotos: {
      list: (profileId) => request(`/birds/${profileId}/photos`),
      delete: (photoId) => request(`/birds/photos/${photoId}`, { method: 'DELETE' }),
      fileUrl: (photoId) => `${BASE}/birds/photos/${photoId}/file`,
      upload: async (profileId, file, onProgress, uploadedBy) => {
        const fd = new FormData()
        fd.append('file', file)
        const token = tokenStore.get()
        const qs = uploadedBy ? `?uploaded_by=${encodeURIComponent(uploadedBy)}` : ''
        // Same fix, same reason, as recordings.upload above — XHR can
        // silently send an empty body for a FormData containing a File
        // on Safari specifically; fetch() doesn't have this bug. This
        // caller (BirdProfile.jsx) renders progress as `progress * 100`,
        // a 0-1 fraction — matches what the old xhr.upload.onprogress
        // callback actually produced, so kept as 0/1 here rather than
        // the 0-100 scale used above (that one really was a different,
        // separate bug — this one wasn't).
        if (onProgress) onProgress(0)
        let res
        try {
          clearApiCache()
          res = await fetch(`${BASE}/birds/${profileId}/photos${qs}`, {
            method: 'POST',
            headers: token ? { 'Authorization': 'Bearer ' + token } : {},
            body: fd,
          })
        } catch (e) {
          throw new Error('Can’t reach the server')
        }
        if (onProgress) onProgress(1)
        if (res.status < 300) {
          try { return await res.json() }
          catch { throw new Error('Invalid response') }
        }
        let msg = `Photo upload failed (${res.status})`
        try { msg = extractErrorDetail((await res.json())?.detail, msg) } catch {}
        throw new Error(msg)
      },
    },
    calls: (id) => request(`/birds/${id}/calls`),
    presenceHistory: (id) => request(`/birds/${id}/presence-history`),
    // Comments (shared across all users)
    comments:        (id) => request(`/birds/${id}/comments`),
    postComment:     (id, body, author) => request(`/birds/${id}/comments`, {
      method: 'POST', body: JSON.stringify({ body, author })
    }),
    deleteComment:   (id, commentId) => request(`/birds/${id}/comments/${commentId}`, { method: 'DELETE' }),
    updateComment:   (id, commentId, body) => request(`/birds/${id}/comments/${commentId}`, {
      method: 'PUT', body: JSON.stringify({ body })
    }),
    recentComments:  (limit = 10) => request(`/birds/comments/recent?limit=${limit}`),
    // Keep updateNotes for backward compat (now posts a comment)
    updateNotes:     (id, body, author) => request(`/birds/${id}/comments`, {
      method: 'POST', body: JSON.stringify({ body, author: author || 'Me' })
    }),
  },

  outputs: {
    mqttTest: () => request('/settings/outputs/mqtt-test', { method: 'POST' }),
    detectionLog: (lines = 200) => request(`/settings/outputs/detection-log?lines=${lines}`),
    overlayToken: () => request('/settings/outputs/overlay-token', { method: 'POST' }),
    overlayOff: () => request('/settings/outputs/overlay-token', { method: 'DELETE' }),
    metricsToken: () => request('/settings/outputs/metrics-token', { method: 'POST' }),
    metricsOff: () => request('/settings/outputs/metrics-token', { method: 'DELETE' }),
  },
  species: {
    languages: () => request('/species/languages'),
    names: (locale) => request(`/species/names?locale=${encodeURIComponent(locale)}`),
  },
  bridges: {
    list: () => request('/bridges'),
    remove: (id) => request(`/bridges/${id}`, { method: 'DELETE' }),
  },
  // Setting up, updating and rolling back stations (api/stations.py).
  stations: {
    network: () => request('/stations/network'),
    find: () => request('/stations/find'),
    install: (body) => request('/stations/install', { method: 'POST', body: JSON.stringify(body) }),
    installStatus: (job) => request(`/stations/install/${job}`),
    // Through a station on the same network as the new Pi.
    tailnet: (id) => request(`/stations/${id}/tailnet`),
    joinTailnet: (id, body = {}) => request(`/stations/${id}/tailnet`, { method: 'POST', body: JSON.stringify(body) }),
    findThrough: (id) => request(`/stations/${id}/find`, { method: 'POST' }),
    installThrough: (id, body) => request(`/stations/${id}/install`, { method: 'POST', body: JSON.stringify(body) }),
    task: (id) => request(`/stations/tasks/${id}`),
    updates: () => request('/stations/updates'),
    update: (id, version, serverUrl) => request(`/stations/${id}/update`, { method: 'POST', body: JSON.stringify({ version, server_url: serverUrl }) }),
    autoUpdate: (id, enabled) => request(`/stations/${id}/auto-update`, { method: 'PUT', body: JSON.stringify({ enabled }) }),
    updateCommand: (id, serverUrl) => request(`/stations/${id}/update-command`, { method: 'POST', body: JSON.stringify({ server_url: serverUrl }) }),
  },
  devices: {
    list: () => request('/devices'),
    // Add a station: a new key and the one-line command for the Pi (services/station_setup.py).
    cameraKey: (name, serverUrl) => request('/devices/camera-key', { method: 'POST', body: JSON.stringify({ name, server_url: serverUrl }) }),
    bridgeCode: (name, serverUrl) => request('/devices/bridge-code', { method: 'POST', body: JSON.stringify({ name, server_url: serverUrl }) }),
    setupCode: (name, serverUrl) => request('/devices/setup-code', { method: 'POST',
      body: JSON.stringify({ name, server_url: serverUrl }) }),
    get: (id) => request(`/devices/${id}`),
    rename: (id, name) => request(`/devices/${id}`, { method: 'PATCH', body: JSON.stringify({ name }) }),
    setSync: (id, enabled) => request(`/devices/${id}/sync`, { method: 'POST', body: JSON.stringify({ enabled }) }),
    pushConfig: (id, config) => request(`/devices/${id}/managed-config`, { method: 'PUT', body: JSON.stringify({ config }) }),
    syncLocation: (id) => request(`/devices/${id}/sync-location`, { method: 'POST' }),
    dismissPendingConfig: (id) => request(`/devices/${id}/dismiss-pending-config`, { method: 'POST' }),
    unpair: (id) => request(`/devices/${id}`, { method: 'DELETE' }),
    syncAllFromSettings: () => request('/devices/sync-all-from-settings', { method: 'POST' }),
    exportConfigProfile: (id) => `/api/v1/devices/${id}/config-profile`,  // direct download URL
    importConfigProfile: (id, config) => request(`/devices/${id}/config-profile`, {
      method: 'POST',
      body: JSON.stringify({ config }),
    }),
    logs: (id, lines = 200, password = '', user = 'pi') => request(
      `/devices/${id}/logs?lines=${lines}${password ? '&ssh_password=' + encodeURIComponent(password) : ''}${user && user !== 'pi' ? '&ssh_user=' + encodeURIComponent(user) : ''}`),
    setupSshKey: (id, ssh_password, ssh_user = 'pi') =>
      request(`/devices/${id}/setup-ssh-key`, { method: 'POST', body: JSON.stringify({ ssh_password, ssh_user }) }),
    setIp: (id, ip) => request(`/devices/${id}/ip`, { method: 'PUT', body: JSON.stringify({ ip_address: ip }) }),
    setConnectVia: (id, via) => request(`/devices/${id}/connect-via`, { method: 'PUT', body: JSON.stringify({ connect_via: via }) }),
    saveSshCredentials: (id, { username, password } = {}) => {
      const body = {}
      if (username !== undefined) body.username = username
      if (password !== undefined) body.password = password
      return request(`/devices/${id}/ssh-credentials`, { method: 'PUT', body: JSON.stringify(body) })
    },
    configStatus: (id) => request(`/devices/${id}/config-status`),
  },
  nearMisses: {
    summary: (days = 90) => request(`/near-misses/summary?days=${days}`),
    nightSpecies: () => request(`/near-misses/night-species`),
    list: ({ species, days = 90, limit = 50 } = {}) =>
      request(`/near-misses?days=${days}&limit=${limit}${species ? `&species=${encodeURIComponent(species)}` : ''}`),
  },
  logs: {
    server:        (n = 500, level = '') => request(`/logs/server?n=${n}${level ? '&level='+level : ''}`),
    serverHistory: (n = 500) => request(`/logs/server/history?n=${n}`),
    devices:       () => request('/logs/devices'),
    device:        (id, lines = 200) => request(`/logs/devices/${id}?lines=${lines}`),
    serverWsUrl:   () => {
      const proto = location.protocol === 'https:' ? 'wss' : 'ws'
      return `${proto}://${location.host}/api/v1/logs/server/stream`
    },
  },
  shares: {
    list: (includeExpired = false) => request(`/shares${includeExpired ? '?include_expired=true' : ''}`),
    revoke: (token) => request(`/shares/${encodeURIComponent(token)}`, { method: 'DELETE' }),
  },
  settings: {
    get: () => request('/settings'),
    dashboardSections: () => request('/settings/dashboard-sections'),
    tailscaleStatus: () => request('/settings/tailscale-status'),
    sendTestEmail: () => request('/settings/test-email', { method: 'POST' }),
    saveEnv: () => request('/settings/save-env', { method: 'POST' }),
    sendTestNewBirdEmail: () => request('/settings/test-new-bird-email', { method: 'POST' }),
    sendTestDigestEmail:  () => request('/settings/test-digest-email',   { method: 'POST' }),
    update: (body) => request('/settings', { method: 'PUT', body: JSON.stringify(body) }),
    searchLocation: (q) => request(`/settings/location/search?q=${encodeURIComponent(q)}`),
    locale: (lat, lon) => request(`/settings/location/locale?lat=${lat}&lon=${lon}`),
    deletedCount:   () => request('/settings/deleted-count'),
    cleanupDeleted: (deleteFiles = true) => request(`/settings/cleanup-deleted?delete_files=${deleteFiles}`, { method: 'POST' }),
    emptyCount:     () => request('/settings/empty-recordings-count'),
    purgeEmpty:     (mode = 'no_detections', deleteFiles = true) =>
      request(`/settings/purge-empty-recordings?mode=${mode}&delete_files=${deleteFiles}`, { method: 'POST' }),
    activityLogPurge: () => request('/recordings/activity-log/purge', { method: 'POST' }),
    deviceKeys: {
      list: () => request('/settings/device-keys'),
      create: (name) => request('/settings/device-keys', { method: 'POST', body: JSON.stringify({ name }) }),
      delete: (id) => request(`/settings/device-keys/${id}`, { method: 'DELETE' }),
    },
    geomodelStatus:   () => request('/settings/geomodel/status'),
    geomodelDownload: () => request('/settings/geomodel/download', { method: 'POST' }),
    haikubox: {
      status: () => request('/settings/haikubox/status'),
      sync:   () => request('/settings/haikubox/sync', { method: 'POST' }),
    },
    birdWeather: {
      test: () => request('/settings/birdweather/test', { method: 'POST' }),
      sync: () => request('/settings/birdweather/sync-now', { method: 'POST' }),
      shareTest: () => request('/settings/birdweather/share-test', { method: 'POST' }),
      shareNow:  () => request('/settings/birdweather/share-now', { method: 'POST' }),
    },
    birdnetGo: {
      test: () => request('/settings/birdnetgo/test', { method: 'POST' }),
      sync: () => request('/settings/birdnetgo/sync-now', { method: 'POST' }),
    },
    birdBuddy: {
      feeders: () => request('/settings/bird-buddy/feeders'),
      sync:    () => request('/settings/bird-buddy/sync-now', { method: 'POST' }),
    },
    inat: {
      refreshNow: () => request('/settings/inat/refresh-now', { method: 'POST' }),
      test: () => request('/settings/inat/test', { method: 'POST' }),
    },
    testAiKey: (body) => request('/settings/ai/test', { method: 'POST', body: JSON.stringify(body) }),
    // apiKey: the optional Ollama proxy key, typed but not saved yet (sent in the body, never the URL)
    ollamaModels: (baseUrl, apiKey) => request('/settings/ai/ollama/models', { method: 'POST', body: JSON.stringify({ base_url: baseUrl || undefined, api_key: apiKey || undefined }) }),
    ollamaPull: (model, baseUrl, apiKey) => request('/settings/ai/ollama/pull', { method: 'POST', body: JSON.stringify({ model, base_url: baseUrl || undefined, api_key: apiKey || undefined }) }),
    getAiUsage: () => request('/settings/ai/usage'),
  },

  liveDetect: {
    // Analyzes one short clip. source='phone' needs `blob` (a WebM/Opus
    // Blob from MediaRecorder); source='device' needs deviceId+micName
    // instead and ignores blob entirely — the server fetches the clip
    // itself via the same /listen path the mic-check Listen button uses.
    //
    // Deliberately bypasses request() rather than calling it the way
    // every other endpoint here does — request() unconditionally sets
    // Content-Type: application/json on every call, which would stomp
    // on the multipart boundary header the browser needs to set itself
    // for a FormData body. recordings.upload() above has the exact same
    // constraint and solves it the same way, for the same reason.
    analyze: async (source, { blob, deviceId, micName, latitude, longitude, minConfidence } = {}) => {
      const fd = new FormData()
      fd.append('source', source)
      if (source === 'phone' && blob) fd.append('file', blob, 'clip.webm')
      if (source === 'device') {
        if (deviceId) fd.append('device_id', deviceId)
        if (blob) fd.append('file', blob, 'clip.wav')   // station audio already fetched for playback
        else if (micName) fd.append('mic_name', micName)
      }
      if (latitude != null) fd.append('latitude', latitude)
      if (longitude != null) fd.append('longitude', longitude)
      if (minConfidence != null) fd.append('min_confidence', minConfidence)

      const token = tokenStore.get()
      const headers = token ? { Authorization: 'Bearer ' + token } : {}
      const res = await fetch(`${BASE}/live-detect/analyze`, { method: 'POST', body: fd, headers })
      if (res.status === 401) {
        tokenStore.clear()
        if (!SIGNED_OUT_PAGES.includes(window.location.pathname)) window.location.href = '/login'
        throw new Error('Not authenticated')
      }
      if (!res.ok) {
        let msg = `Live Detect analyze failed (${res.status})`
        try { msg = extractErrorDetail((await res.json())?.detail, msg) } catch {}
        throw new Error(msg)
      }
      return res.json()
    },

    // Consolidates a session into one Recording — same multipart/no-
    // request() reasoning as analyze() above (a FormData body needs the
    // browser's own Content-Type boundary header, not request()'s
    // hardcoded application/json).
    saveSession: async (audioBlob, recordingIds, sessionStart, deviceId, { latitude, longitude } = {}) => {
      const fd = new FormData()
      const ext = /wav/.test(audioBlob.type) ? 'wav' : /mp4|aac|m4a/.test(audioBlob.type) ? 'm4a' : 'webm'
      fd.append('file', audioBlob, `session.${ext}`)
      fd.append('recording_ids', JSON.stringify(recordingIds))
      fd.append('session_start', sessionStart)
      if (deviceId) fd.append('device_id', deviceId)
      if (latitude != null) fd.append('latitude', latitude)
      if (longitude != null) fd.append('longitude', longitude)

      const token = tokenStore.get()
      const headers = token ? { Authorization: 'Bearer ' + token } : {}
      clearApiCache()
      const res = await fetch(`${BASE}/live-detect/save-session`, { method: 'POST', body: fd, headers })
      if (res.status === 401) {
        tokenStore.clear()
        if (!SIGNED_OUT_PAGES.includes(window.location.pathname)) window.location.href = '/login'
        throw new Error('Not authenticated')
      }
      if (!res.ok) {
        let msg = `Saving the session failed (${res.status})`
        try { msg = extractErrorDetail((await res.json())?.detail, msg) } catch {}
        throw new Error(msg)
      }
      return res.json()
    },
  },

  diagnostics: {
    run:        (mode = 'full', sshPassword = '') => request(`/diagnostics/run?mode=${mode}&ssh_password=${encodeURIComponent(sshPassword)}`),
    vacuum:     () => request('/diagnostics/db/vacuum', { method: 'POST' }),
    queryPlan:  () => request('/diagnostics/db/query-plan'),
    reportUrl:  (mode = 'full', includeLogs = false, sshPassword = '') =>
      `${BASE}/diagnostics/report?mode=${mode}&include_logs=${includeLogs}&ssh_password=${encodeURIComponent(sshPassword)}`,
    emailReport: (to, mode = 'full', includeLogs = false, sshPassword = '') =>
      request(`/diagnostics/report/email?to=${encodeURIComponent(to)}&mode=${mode}&include_logs=${includeLogs}&ssh_password=${encodeURIComponent(sshPassword)}`,
        { method: 'POST' }),
    listen: async (deviceId, micName) => {
      const token = tokenStore.get()
      const headers = token ? { Authorization: `Bearer ${token}` } : {}
      const resp = await fetch(`${BASE}/diagnostics/devices/${deviceId}/listen?name=${encodeURIComponent(micName)}`, { headers })
      if (!resp.ok) throw new Error(`Listen failed (${resp.status})`)
      return resp.blob()
    },
    micFrequencyResponse: async ({ source, blob, deviceId, micName }) => {
      const fd = new FormData()
      fd.append('source', source)
      if (source === 'phone' && blob) fd.append('file', blob, 'clip.webm')
      if (source === 'device') {
        if (deviceId) fd.append('device_id', deviceId)
        if (micName) fd.append('mic_name', micName)
      }
      const token = tokenStore.get()
      const headers = token ? { Authorization: 'Bearer ' + token } : {}
      const res = await fetch(`${BASE}/diagnostics/mic-frequency-response`, { method: 'POST', body: fd, headers })
      if (!res.ok) {
        let msg = `Mic frequency response failed (${res.status})`
        try { msg = extractErrorDetail((await res.json()).detail, msg) } catch {}
        throw new Error(msg)
      }
      return res.json()
    },
  },

  // Night flight calls (Nighthawk) and experimental model status
  nightCalls: {
    status: () => request('/night-calls/status'),
    downloadBirdnet3: () => request('/night-calls/birdnet3/download', { method: 'POST' }),
    downloadPerch2: () => request('/night-calls/perch2/download', { method: 'POST' }),
    nights: (limit = 60) => request(`/night-calls/nights?limit=${limit}`),
    list: (night, includeUnnarrowed = false) => request(`/night-calls?night=${encodeURIComponent(night)}${includeUnnarrowed ? '&include_unnarrowed=true' : ''}`),
    // opts: levels (array of species/group/family/order), minProb (0-1), q, limit
    range: (start, end, { levels, minProb = 0, q = '', limit = 500 } = {}) => {
      const p = new URLSearchParams({ start, end, limit: String(limit) })
      if (levels) p.set('levels', levels.join(','))
      if (minProb > 0) p.set('min_prob', String(minProb))
      if (q.trim()) p.set('q', q.trim())
      return request(`/night-calls?${p}`)
    },
    get: (id) => request(`/night-calls/${id}`),
    spectrogramUrl: (id, large = false) => mediaUrl(`${BASE}/night-calls/${id}/spectrogram${large ? '?large=true' : ''}`),
    audioUrl: (id) => mediaUrl(`${BASE}/night-calls/${id}/audio`),
    remove: (id) => request(`/night-calls/${id}`, { method: 'DELETE' }),
  },
  batActivity: {
    list: (limit = 50) => request(`/bat-activity?limit=${limit}`),
    delete: (id) => request(`/bat-activity/${id}`, { method: 'DELETE' }),
    audioUrl: (id) => mediaUrl(`${BASE}/bat-activity/${id}/audio`),
    audioEnhancedUrl: (id) => mediaUrl(`${BASE}/bat-activity/${id}/audio/enhanced`),
  },

  tv: {
    // Approve an Apple TV's sign-in code (api/tv.py)
    approve: (code) => request('/tv/pair/approve', { method: 'POST', body: JSON.stringify({ code }) }),
  },
  auth: {
    // Password reset link from Global Admin (services/password_reset.py).
    resetCheck: (token) => request(`/auth/reset-password?token=${encodeURIComponent(token)}`),
    resetPassword: (token, password) => request('/auth/reset-password', { method: 'POST', body: JSON.stringify({ token, password }) }),
    // Live Detect-only sign-in for the Apple Watch app (30 days)
    watchToken: () => request('/auth/watch-token', { method: 'POST' }),
    deleteAccount: (password) => request('/auth/me/delete', { method: 'POST', body: JSON.stringify({ password }) }),
    login: async (username, password, rememberMe = false) => {
      const fd = new FormData()
      fd.append('username', username)
      fd.append('password', password)
      fd.append('remember_me', rememberMe ? 'true' : 'false')
      const res = await fetch(`${BASE}/auth/login`, { method: 'POST', body: fd })
      if (!res.ok) throw new Error('Invalid credentials')
      const data = await res.json()
      tokenStore.set(data.access_token)
      if (data.username) localStorage.setItem('chirp_user', data.username)
      return data
    },
    // The raw Response (App.jsx needs the status); whoami() for the profile.
    me: () => {
      const token = tokenStore.get()
      return fetch(`${BASE}/auth/me`, {
        headers: token ? { Authorization: 'Bearer ' + token } : {}
      })
    },
    whoami: async () => {
      const token = tokenStore.get()
      const r = await fetch(`${BASE}/auth/me`, { headers: token ? { Authorization: 'Bearer ' + token } : {} })
      return r.ok ? r.json() : null
    },
    logout: () => tokenStore.clear(),
    // Sign-ins last 30 days and renew as the app opens (api/auth.py
    // /me/renew), at most twice a day, so regular users stay signed in.
    renew: async () => {
      if (!tokenStore.get()) return
      try {
        const last = Number(localStorage.getItem('chirp_renewed_at') || 0)
        if (Date.now() - last < 12 * 3600 * 1000) return
        const res = await fetch(`${BASE}/auth/me/renew`, { method: 'POST', headers: { Authorization: `Bearer ${tokenStore.get()}` } })
        if (!res.ok) return
        const data = await res.json()
        if (data.access_token) { tokenStore.set(data.access_token); localStorage.setItem('chirp_renewed_at', String(Date.now())) }
      } catch { /* offline: try next time */ }
    },
    // The public demo (api/auth.py): passwordless, read-only, a few hours.
    demoAvailable: async () => {
      try { const r = await fetch(`${BASE}/auth/demo`); return r.ok ? (await r.json()).available : false } catch { return false }
    },
    demo: async () => {
      const res = await fetch(`${BASE}/auth/demo`, { method: 'POST' })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) throw new Error(data.detail || 'The demo isn\'t available right now.')
      tokenStore.set(data.access_token)
      localStorage.setItem('chirp_user', data.username)
      return data
    },
    updateNotificationPrefs: (prefs) => request('/auth/me/notification-prefs', {
      method: 'PUT', body: JSON.stringify(prefs)
    }),
    getProfile: () => request('/auth/me/profile'),
    updateProfile: (body) => request('/auth/me/profile', {
      method: 'PUT', body: JSON.stringify(body)
    }),
    uploadPhoto: (file) => {
      const token = tokenStore.get()
      const formData = new FormData()
      formData.append('photo', file)
      // Can't use the shared request() helper here — it always sets
      // Content-Type: application/json, but multipart/form-data needs the
      // browser to set its own Content-Type with the multipart boundary.
      clearApiCache()
      return fetch(`${BASE}/auth/me/photo`, {
        method: 'PUT',
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        body: formData,
      }).then(async res => {
        if (!res.ok) {
          const err = await res.text()
          throw new Error(`API ${res.status}: ${err}`)
        }
        return res.json()
      })
    },
    register: (username, email, password, inviteCode) => request('/auth/register', {
      method: 'POST',
      body: JSON.stringify({
        username, email, password,
        ...(inviteCode ? { invite_code: inviteCode } : {}),
      }),
    }),
    users: {
      list: () => request('/auth/users'),
      create: (body) => request('/auth/users', { method: 'POST', body: JSON.stringify(body) }),
      setPassword: (id, pw) => request(`/auth/users/${id}/password`, { method: 'PUT', body: JSON.stringify({ password: pw }) }),
      setActive: (id, active) => request(`/auth/users/${id}/active`, { method: 'PUT', body: JSON.stringify({ active }) }),
      changeRole: (id, role) => request(`/auth/users/${id}/role`, { method: 'PUT', body: JSON.stringify({ role }) }),
      delete: (id) => request(`/auth/users/${id}`, { method: 'DELETE' }),
      approve: (id) => request(`/auth/users/${id}/approve`, { method: 'POST' }),
    },
    // Server-side logout event for the activity log (best-effort — separate
    // from api.auth.logout above, which only clears the local token and
    // never touches the network). Called from App.jsx's handleLogout.
    logoutEvent: () => request('/auth/logout', { method: 'POST' }),
    activity: {
      ping: (path) => request('/auth/activity/ping', { method: 'POST', body: JSON.stringify({ path }) }),
      list: (params = {}) => {
        const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== '')).toString()
        return request(`/auth/activity${qs ? `?${qs}` : ''}`)
      },
      count: (params = {}) => {
        const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== '')).toString()
        return request(`/auth/activity/count${qs ? `?${qs}` : ''}`)
      },
      summary: (days) => request(`/auth/activity/summary${days ? `?days=${days}` : ''}`),
    },
  },

  // Internal admin-only technical docs (see app/api/techdocs.py) — every
  // route there requires admin, matching everything else under api.auth
  // above. list() returns JSON so it uses the normal request() wrapper;
  // page() and asset() can't — request() only knows how to parse a JSON
  // body (anything else comes back as null, confirmed by reading its
  // actual implementation rather than assuming), and an <img src> can't
  // attach an Authorization header regardless — so both do their own
  // authenticated fetch, the same real pattern already used for
  // settings.backup.download() and spectrogram images. Ported from
  // chirp-server.
  techdocs: {
    list: () => request('/techdocs/pages'),
    page: async (id) => {
      const token = tokenStore.get()
      const res = await fetch(`${BASE}/techdocs/pages/${id}`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      return res.text()
    },
    assetUrl: async (filename) => {
      const token = tokenStore.get()
      const res = await fetch(`${BASE}/techdocs/assets/${filename}`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const blob = await res.blob()
      return URL.createObjectURL(blob)
    },
  },
}

// Backward-compat aliases used by UserManagement.jsx
api.auth.createUser = api.auth.users.create
api.auth.setActive  = api.auth.users.setActive
api.auth.deleteUser = api.auth.users.delete
api.auth.changePassword = (id, pw) => api.auth.users.setPassword(id, pw)

export function createWebSocket(onMessage) {
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  const ws = new WebSocket(`${proto}//${window.location.host}/ws`)

  ws.onmessage = (event) => {
    try {
      const msg = JSON.parse(event.data)
      if (msg.type === 'heartbeat') return   // server keepalive — ignore
      if (onMessage) onMessage(msg)
    } catch {}
  }

  return ws
}
