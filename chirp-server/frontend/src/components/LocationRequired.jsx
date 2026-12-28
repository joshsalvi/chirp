import { useEffect, useState } from 'react'
import { MapPin, Loader2, LocateFixed, Search } from 'lucide-react'
import { api } from '../lib/api'

// A site needs a location: BirdNET only suggests birds that live there, and
// eBird, range maps, sunrise and local time all come from it. Admins can't
// close this until one is saved; everyone else sees a note.
export default function LocationRequired({ isAdmin }) {
  const [need, setNeed] = useState(false)
  const [q, setQ] = useState('')
  const [results, setResults] = useState([])
  const [pick, setPick] = useState(null)
  const [busy, setBusy] = useState('')
  const [error, setError] = useState(null)

  useEffect(() => {
    const check = () => api.settings.get()
      .then(s => setNeed(s && (s.latitude == null || s.longitude == null)))
      .catch(() => {})
    check()
    window.addEventListener('chirp-settings-saved', check)
    return () => window.removeEventListener('chirp-settings-saved', check)
  }, [])

  if (!need) return null

  if (!isAdmin) {
    return (
      <div role="status" className="mx-4 mt-3 rounded-lg border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-xs text-amber-200 flex items-center gap-2">
        <MapPin size={13}/> This site has no location yet, so bird suggestions aren't local. Ask an admin to set it in Settings.
      </div>
    )
  }

  const search = async () => {
    if (!q.trim()) return
    setBusy('search'); setError(null); setResults([])
    try {
      const r = await api.settings.searchLocation(q.trim())
      setResults(r)
      if (!r.length) setError('No places found. Try a town and country.')
    } catch (e) { setError(e.message) }
    setBusy('')
  }

  const here = () => {
    if (!navigator.geolocation) { setError("This browser can't share a location. Search instead."); return }
    setBusy('here'); setError(null)
    navigator.geolocation.getCurrentPosition(async (p) => {
      const lat = Math.round(p.coords.latitude * 1000) / 1000, lon = Math.round(p.coords.longitude * 1000) / 1000
      try {
        const l = await api.settings.locale(lat, lon)
        setPick({ name: `${lat}, ${lon}`, latitude: lat, longitude: lon, ...l })
      } catch (e) { setError(e.message) }
      setBusy('')
    }, () => { setError('Location permission was declined. Search instead.'); setBusy('') }, { timeout: 15000 })
  }

  const save = async () => {
    setBusy('save'); setError(null)
    try {
      await api.settings.update({
        latitude: pick.latitude, longitude: pick.longitude, location_name: pick.name,
        ...(pick.timezone ? { timezone: pick.timezone } : {}),
        ...(pick.temperature_unit ? { temperature_unit: pick.temperature_unit, distance_unit: pick.distance_unit } : {}),
      })
      window.dispatchEvent(new Event('chirp-settings-saved'))
      setNeed(false)
    } catch (e) { setError(e.message) }
    setBusy('')
  }

  return (
    <div className="fixed inset-0 z-[80] bg-black/70 flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-labelledby="loc-title">
      <div className="w-full max-w-md rounded-2xl border border-surface-600 bg-surface-900 p-5 space-y-4 shadow-2xl">
        <div className="space-y-1">
          <h2 id="loc-title" className="text-lg font-semibold text-gray-100 flex items-center gap-2"><MapPin size={18}/> Where is this site?</h2>
          <p className="text-sm text-gray-400">
            Chirp only suggests birds that live there, and uses it for eBird, range maps, sunrise and local time.
            A town is enough; you can change it later in Settings.
          </p>
        </div>
        <div className="flex gap-2">
          <input className="input flex-1" placeholder="Town, region or country" value={q} autoFocus
                 onChange={e => setQ(e.target.value)} onKeyDown={e => e.key === 'Enter' && search()} aria-label="Search for a place"/>
          <button className="btn-secondary flex items-center gap-1.5" onClick={search} disabled={!!busy}>
            {busy === 'search' ? <Loader2 size={13} className="animate-spin"/> : <Search size={13}/>} Search</button>
        </div>
        <button className="text-sm text-chirp-400 hover:text-chirp-300 flex items-center gap-1.5" onClick={here} disabled={!!busy}>
          {busy === 'here' ? <Loader2 size={13} className="animate-spin"/> : <LocateFixed size={13}/>} Use where I am now
        </button>
        {results.length > 0 && !pick && (
          <ul className="max-h-48 overflow-y-auto rounded-lg border border-surface-700 divide-y divide-surface-800">
            {results.map((r, i) => (
              <li key={i}><button className="w-full text-left px-3 py-2 text-sm text-gray-300 hover:bg-surface-800" onClick={() => setPick(r)}>{r.name}</button></li>
            ))}
          </ul>
        )}
        {pick && (
          <div className="rounded-lg border border-chirp-600/40 bg-chirp-600/10 px-3 py-2 text-sm space-y-1">
            <p className="text-gray-200">{pick.name}</p>
            <p className="text-xs text-gray-400">
              {pick.timezone ? `Local time: ${pick.timezone.replace(/_/g, ' ')}` : 'Time zone: set it in Settings'}
              {pick.temperature_unit ? ` · ${pick.temperature_unit === 'C' ? '°C, km' : '°F, miles'}` : ''}
            </p>
            <button className="text-xs text-gray-500 hover:text-gray-300" onClick={() => setPick(null)}>Choose another</button>
          </div>
        )}
        {error && <p className="text-sm text-red-400">{error}</p>}
        <button className="btn-primary w-full flex items-center justify-center gap-1.5" onClick={save} disabled={!pick || !!busy}>
          {busy === 'save' ? <Loader2 size={14} className="animate-spin"/> : null} Save location</button>
      </div>
    </div>
  )
}
