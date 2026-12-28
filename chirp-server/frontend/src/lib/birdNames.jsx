import { createContext, useContext, useEffect, useState } from 'react'
import { api } from './api'

// Bird names in the site's language (Settings → Bird names), or this
// device's choice. English names stay as the tooltip and in links/searches.
const KEY = 'chirp-bird-lang'          // this device: '' = English, missing = follow the site
const Ctx = createContext({ lang: '', names: null })

export function deviceBirdLang() {
  try { return localStorage.getItem(KEY) } catch { return null }
}
export function setDeviceBirdLang(v) {
  try { v === null ? localStorage.removeItem(KEY) : localStorage.setItem(KEY, v) } catch { /* private mode */ }
  window.dispatchEvent(new Event('chirp-bird-lang'))
}

export function BirdNamesProvider({ children }) {
  const [state, setState] = useState({ lang: '', names: null })
  useEffect(() => {
    let stop = false
    const load = async () => {
      let lang = deviceBirdLang()
      if (lang === null) {
        try { lang = (await api.settings.get())?.species_language || '' } catch { lang = '' }
      }
      if (!lang) { if (!stop) setState({ lang: '', names: null }); return }
      try {
        const r = await api.species.names(lang)
        if (!stop) setState({ lang, names: r.names || {} })
      } catch { if (!stop) setState({ lang: '', names: null }) }
    }
    load()
    const h = () => load()
    window.addEventListener('chirp-bird-lang', h)
    window.addEventListener('chirp-settings-saved', h)
    return () => { stop = true; window.removeEventListener('chirp-bird-lang', h); window.removeEventListener('chirp-settings-saved', h) }
  }, [])
  return <Ctx.Provider value={state}>{children}</Ctx.Provider>
}

export const useBirdNames = () => useContext(Ctx)

// A string version, for places that need text (titles, sorting, alt text).
export function useLocalName() {
  const { names } = useContext(Ctx)
  return (name) => (names && name && names[name]) || name
}

export function BirdName({ name }) {
  const { names } = useContext(Ctx)
  const t = names && name ? names[name] : null
  return t ? <span title={name}>{t}</span> : <>{name}</>
}
