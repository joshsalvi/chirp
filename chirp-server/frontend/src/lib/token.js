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
}

// Media URLs (<img>/<audio> src). This server authenticates media like any
// other request, so the path is used as is (the instances fork adds a token).
// iNaturalist's "original" photos run to 2048 px and about 1 MB; its
// 1024 px "large" copy (about 300 KB) is plenty for cards and headers. The
// full-screen photo view uses the address as is.
const INAT_ORIGINAL = /^(https:\/\/(?:static\.inaturalist\.org|inaturalist-open-data\.s3\.amazonaws\.com)\/photos\/\d+\/)original(\.\w+)$/i
export function displayPhoto(url) {
  const m = typeof url === 'string' && url.match(INAT_ORIGINAL)
  return m ? `${m[1]}large${m[2]}` : url
}

export function mediaUrl(path) { return displayPhoto(path) }
