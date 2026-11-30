// The list a recording was opened from (Recordings, a bird's recordings,
// the dashboard's recent ones), kept for this tab, so the recording page can
// move to the next or previous one with a swipe, the arrow buttons or ←/→.
const KEY = 'chirp-recording-trail'

export function rememberTrail(ids) {
  try { sessionStorage.setItem(KEY, JSON.stringify((ids || []).filter(Boolean).slice(0, 500))) } catch { /* private mode: no trail */ }
}

// { newer, older } ids around `id` in the remembered list; null where none.
export function trailAround(id) {
  try {
    const ids = JSON.parse(sessionStorage.getItem(KEY) || '[]')
    const i = ids.indexOf(id)
    if (i < 0) return { newer: null, older: null }
    return { newer: ids[i - 1] || null, older: ids[i + 1] || null }
  } catch {
    return { newer: null, older: null }
  }
}
