/**
 * Settings → Detection → Detection Model: BirdNET v3 (default), 2.4 or Perch v2.
 * Server side: AppSettings.detection_model, services/birdnet3.py and perch.py,
 * api/recordings.py (_main_model). Saves with the Settings Save bar.
 */
import { useEffect, useState } from 'react'
import { api } from '../lib/api'

function modelStatus(st, meanwhile, size) {
  if (!st) return null
  if (st.state === 'ready') return `Model ready (${st.size_mb ?? '?'} MB on the server).`
  if (st.state === 'downloading') {
    const pct = st.total ? Math.round(100 * st.bytes / st.total) : null
    return `Downloading the model${pct != null ? ` (${pct}%)` : ''}… Recordings use ${meanwhile} until it's ready.`
  }
  if (st.state === 'error') return `Download problem: ${st.error}. Recordings use ${meanwhile} meanwhile.`
  return `The model (${size} MB) downloads to the server when you save.`
}

function Choice({ checked, onSelect, title, badge, children }) {
  return (
    <button type="button" onClick={onSelect}
            className="w-full text-left rounded-xl p-3 transition-colors"
            style={{ border: `1px solid ${checked ? 'var(--accent-500)' : 'var(--border-subtle)'}`,
                     background: checked ? 'var(--nav-active-bg)' : 'transparent' }}>
      <span className="flex items-center gap-2">
        <span className="w-4 h-4 rounded-full flex-shrink-0 flex items-center justify-center"
              style={{ border: `2px solid ${checked ? 'var(--accent-400)' : 'var(--text-tertiary)'}` }}>
          {checked && <span className="w-2 h-2 rounded-full" style={{ background: 'var(--accent-400)' }}/>}
        </span>
        <span className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>{title}</span>
        {badge && <span className="text-[10px] uppercase tracking-wide px-1.5 py-0.5 rounded"
                        style={{ background: 'var(--bg-raised)', color: 'var(--accent-400)' }}>{badge}</span>}
      </span>
      <span className="block text-xs mt-1.5 pl-6" style={{ color: 'var(--text-tertiary)', lineHeight: 1.5 }}>{children}</span>
    </button>
  )
}

export default function DetectionModel({ form, setForm }) {
  const [st, setSt] = useState(null)
  const [more, setMore] = useState(null)
  const model = form.detection_model || 'birdnet3'
  const set = k => v => setForm(f => ({ ...f, [k]: v }))

  useEffect(() => {
    let alive = true, timer
    const load = () => api.nightCalls.status()
      .then(s => {
        if (!alive) return
        const m = model === 'perch2' ? s?.perch2 : s?.birdnet3
        setSt(m)
        setMore(s?.more_species)
        if (m?.state === 'downloading') timer = setTimeout(load, 3000)
      })
      .catch(() => {})
    load()
    return () => { alive = false; clearTimeout(timer) }
  }, [model])

  const perch = model === 'perch2'
  const threshold = (
    <div className="ml-6 pl-3 space-y-2" style={{ borderLeft: '2px solid var(--accent-500)' }}>
      <label className="block">
        <span className="flex justify-between text-xs" style={{ color: 'var(--text-secondary)' }}>
          <span>{perch ? 'Perch v2' : 'BirdNET v3'} minimum confidence</span>
          <span className="font-mono">{Math.round((form.exp_birdnet3_min_conf ?? 0.5) * 100)}%</span>
        </span>
        <input type="range" min={0.2} max={0.9} step={0.05} value={form.exp_birdnet3_min_conf ?? 0.5}
               onChange={e => set('exp_birdnet3_min_conf')(Number(e.target.value))} className="w-full accent-chirp-500"/>
      </label>
      <p className="text-xs" style={{ color: 'var(--text-tertiary)' }}>
        The server keeps a bird only if {perch ? 'Perch' : 'v3'} scores it at least this high, on recordings and in Live Detect.
        Default 50%, which kept about 9 in 10 reports correct in testing. BirdNET v3 and Perch share this
        setting; it isn’t comparable to BirdNET 2.4’s minimum.
      </p>
      {st && <p className="text-xs" style={{ color: st.state === 'error' ? '#f87171' : 'var(--text-tertiary)' }}>{perch ? modelStatus(st, 'BirdNET v3', 413) : modelStatus(st, 'BirdNET 2.4', 557)}</p>}
      {more && <p className="text-xs" style={{ color: more.state === 'error' ? '#f87171' : 'var(--text-tertiary)' }}>
        {more.state === 'ready' ? `Names ${perch ? '10,000' : '9,500'}+ species worldwide, and reports only those expected at your location.`
          : more.state === 'error' ? `Ranges for ${more.species?.toLocaleString()} less common birds didn't download: ${more.error}. The other 6,500 work as usual.`
          : `Fetching ranges for ${more.species?.toLocaleString()} more birds…`}
      </p>}
      {st && (st.state === 'error' || st.state === 'missing' || st.state === 'idle') && (
        <button className="btn-secondary text-xs px-2 py-1"
                onClick={() => (perch ? api.nightCalls.downloadPerch2() : api.nightCalls.downloadBirdnet3()).then(setSt).catch(() => {})}>
          Download now
        </button>
      )}
    </div>
  )

  return (
    <div className="space-y-3">
      <Choice checked={model === 'birdnet3'} onSelect={() => set('detection_model')('birdnet3')}
              title="BirdNET v3" badge="Recommended">
        Finds about twice as many species as 2.4 at the same accuracy, with far fewer false alarms from noise.
        Owls need a hoot at the owl's pitch, and in daylight a score of 80% or more.
      </Choice>

      {model === 'birdnet3' && threshold}

      <Choice checked={perch} onSelect={() => set('detection_model')('perch2')}
              title="Google Perch v2">
        Google’s wildlife sound model. In testing it found fewer birds than BirdNET v3 and had the
        fewest false alarms from noise. Uses the same owl check.
      </Choice>

      {perch && threshold}

      <Choice checked={model === 'birdnet24'} onSelect={() => set('detection_model')('birdnet24')}
              title="BirdNET 2.4">
        The earlier model. Shows its own settings below when chosen.
      </Choice>

      {model === 'birdnet24' && (
        <label className="ml-6 pl-3 flex items-start justify-between gap-4" style={{ borderLeft: '2px solid var(--accent-500)' }}>
          <span>
            <span className="block text-sm" style={{ color: 'var(--text-primary)' }}>Compare with BirdNET v3</span>
            <span className="block text-xs mt-0.5" style={{ color: 'var(--text-tertiary)' }}>
              Also scores each new recording with v3 and shows what it heard on the recording page. Nothing else changes.
            </span>
          </span>
          <input type="checkbox" checked={!!form.exp_birdnet3_shadow} onChange={e => set('exp_birdnet3_shadow')(e.target.checked)}
                 className="w-4 h-4 accent-chirp-500 flex-shrink-0 mt-0.5"/>
        </label>
      )}

      <p className="text-xs" style={{ color: 'var(--text-tertiary)' }}>
        BirdNET v3 is a developer preview (CC BY-SA 4.0); its terms prohibit poaching and military use. Perch v2 is by Google Research (Apache 2.0).
      </p>
    </div>
  )
}
