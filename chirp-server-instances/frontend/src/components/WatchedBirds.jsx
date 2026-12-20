/**
 * Watched birds on one day: where the 7 pm "Your watched birds today" push
 * opens. Same numbers as the push (GET /notifications/watches/day): each
 * watched species heard, with recordings, best confidence and first and
 * last time heard, then the ones not heard.
 */
import { useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { ArrowLeft, ChevronLeft, ChevronRight, Play, Eye, Settings2 } from 'lucide-react'
import { api, mediaUrl } from '../lib/api'
import { BirdIcon } from './BirdBatIcons'

const iso = d => d.toISOString().slice(0, 10)
const shift = (dateStr, days) => {
  const d = new Date(dateStr + 'T12:00:00Z')
  d.setUTCDate(d.getUTCDate() + days)
  return iso(d)
}
const today = () => iso(new Date(Date.now() - new Date().getTimezoneOffset() * 60000))

function Stat({ value, label, small }) {
  return (
    <div className="rounded-2xl px-3 py-3 text-center" style={{ background: 'var(--bg-raised)' }}>
      <p className={`font-display font-bold leading-none whitespace-nowrap ${small ? 'text-lg pt-1' : 'text-2xl'}`} style={{ color: 'var(--accent-400)' }}>{value}</p>
      <p className="text-[11px] mt-1.5 uppercase tracking-wide" style={{ color: 'var(--text-tertiary)' }}>{label}</p>
    </div>
  )
}

function Photo({ sp, dim }) {
  return (
    <span className="w-11 h-11 rounded-full overflow-hidden flex-shrink-0 flex items-center justify-center"
          style={{ background: 'var(--bg-raised)', border: '1px solid var(--border-subtle)', opacity: dim ? 0.5 : 1 }}>
      {sp.photo_url
        ? <img src={mediaUrl(sp.photo_url)} alt="" loading="lazy" className="w-full h-full object-cover"/>
        : <BirdIcon size={18} style={{ color: 'var(--text-tertiary)' }}/>}
    </span>
  )
}

const profileLink = sp => sp.profile_id ? `/library/${sp.profile_id}` : `/bird?label=${encodeURIComponent(sp.name)}`

function HeardRow({ sp }) {
  const times = sp.first_heard === sp.last_heard ? sp.first_heard : `${sp.first_heard} – ${sp.last_heard}`
  return (
    <li className="flex items-center gap-3 py-2.5">
      <Link to={profileLink(sp)} className="flex items-center gap-3 flex-1 min-w-0" style={{ textDecoration: 'none' }}>
        <Photo sp={sp}/>
        <span className="min-w-0 flex-1">
          <span className="block text-sm font-semibold truncate" style={{ color: 'var(--text-primary)' }}>{sp.name}</span>
          <span className="block text-[11px] truncate" style={{ color: 'var(--text-tertiary)' }}>
            {[times, sp.best != null && `best ${Math.round(sp.best * 100)}%`].filter(Boolean).join(' · ')}
          </span>
        </span>
        <span className="text-right flex-shrink-0">
          <span className="block font-display text-lg font-semibold tabular-nums leading-none" style={{ color: 'var(--text-primary)' }}>{sp.recordings}</span>
          <span className="block text-[10px] mt-0.5" style={{ color: 'var(--text-tertiary)' }}>{sp.recordings === 1 ? 'recording' : 'recordings'}</span>
        </span>
      </Link>
      {sp.best_recording_id && (
        <Link to={`/recordings/${sp.best_recording_id}`} aria-label={`Best recording of ${sp.name}`}
              className="w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0"
              style={{ background: 'var(--nav-active-bg)', color: 'var(--accent-400)' }}>
          <Play size={13} fill="currentColor"/>
        </Link>
      )}
    </li>
  )
}

export default function WatchedBirds() {
  const [params, setParams] = useSearchParams()
  const navigate = useNavigate()
  const date = params.get('date') || today()
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    setData(null); setError(null)
    api.notifications.watchedDay(date).then(setData).catch(e => setError(e.message || 'Could not load your watched birds'))
  }, [date])

  const go = days => setParams({ date: shift(date, days) }, { replace: true })
  const atLatest = date >= today()
  const heard = data?.species.filter(s => s.recordings > 0) || []
  const quiet = data?.species.filter(s => !s.recordings) || []

  return (
    <div className="max-w-2xl mx-auto px-4 md:px-6 py-5 md:py-8 space-y-4 animate-fade-in">
      <button className="btn-ghost text-sm flex items-center gap-1.5 -ml-2" onClick={() => navigate('/notifications')}>
        <ArrowLeft size={14}/> Notifications
      </button>

      <div className="flex items-end justify-between gap-3">
        <div className="min-w-0">
          <p className="text-[11px] uppercase tracking-widest" style={{ color: 'var(--accent-400)' }}>
            Watched birds{data?.partial ? ' · so far today' : ''}
          </p>
          <h1 className="font-display text-2xl font-bold leading-tight" style={{ color: 'var(--text-primary)' }}>
            {data?.day || new Date(date + 'T12:00:00').toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' })}
          </h1>
        </div>
        <div className="flex gap-1.5 flex-shrink-0">
          <button onClick={() => go(-1)} aria-label="Previous day" data-haptic="selection"
                  className="w-9 h-9 rounded-full flex items-center justify-center" style={{ background: 'var(--bg-raised)', color: 'var(--text-secondary)' }}>
            <ChevronLeft size={18}/>
          </button>
          <button onClick={() => go(1)} disabled={atLatest} aria-label="Next day" data-haptic="selection"
                  className="w-9 h-9 rounded-full flex items-center justify-center disabled:opacity-30" style={{ background: 'var(--bg-raised)', color: 'var(--text-secondary)' }}>
            <ChevronRight size={18}/>
          </button>
        </div>
      </div>

      {error && <p className="text-sm" style={{ color: 'var(--pastel-red)' }}>{error}</p>}
      {!data && !error && (
        <div className="space-y-3"><div className="skeleton h-20 rounded-2xl"/><div className="skeleton h-64 rounded-2xl"/></div>
      )}

      {data && data.watched === 0 && (
        <div className="card p-8 text-center">
          <Eye size={26} style={{ color: 'var(--text-tertiary)', margin: '0 auto 10px' }}/>
          <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>{data.disabled ? 'All your watched birds are disabled.' : "You aren't watching any birds yet."}</p>
          <button className="btn-primary text-sm mt-4" onClick={() => navigate('/settings?tab=mine')}>{data.disabled ? 'Turn some back on' : 'Choose birds to watch'}</button>
        </div>
      )}

      {data && data.watched > 0 && (
        <>
          <div className="grid grid-cols-3 gap-2">
            <Stat value={`${data.heard}/${data.watched}`} label="heard"/>
            <Stat value={data.recordings} label="recordings"/>
            <Stat value={earliest(heard)} label="first heard" small/>
          </div>

          {heard.length > 0 ? (
            <section className="card px-4 pt-4 pb-1">
              <h2 className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>Heard</h2>
              <ul className="divide-y" style={{ borderColor: 'var(--border-subtle)' }}>
                {heard.map(sp => <HeardRow key={sp.name} sp={sp}/>)}
              </ul>
            </section>
          ) : (
            <div className="card p-6 text-center">
              <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>
                {data.partial ? 'None of your watched birds have been heard yet today.' : 'None of your watched birds were heard this day.'}
              </p>
            </div>
          )}

          {quiet.length > 0 && (
            <section className="card px-4 pt-4 pb-3">
              <h2 className="text-sm font-semibold mb-2" style={{ color: 'var(--text-primary)' }}>Not heard</h2>
              <div className="flex flex-wrap gap-2">
                {quiet.map(sp => (
                  <Link key={sp.name} to={profileLink(sp)} className="flex items-center gap-2 pr-3 rounded-full"
                        style={{ background: 'var(--bg-raised)', textDecoration: 'none' }}>
                    <Photo sp={sp} dim/>
                    <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>{sp.name}</span>
                  </Link>
                ))}
              </div>
            </section>
          )}

          <button className="btn-ghost text-xs flex items-center gap-1.5 mx-auto" onClick={() => navigate('/settings?tab=mine')}>
            <Settings2 size={13}/> Manage watched birds
          </button>
        </>
      )}
    </div>
  )
}

// Earliest "h:mm AM/PM" among heard species.
function earliest(list) {
  const mins = t => {
    const m = /(\d+):(\d+) (AM|PM)/.exec(t || '')
    return m ? ((+m[1] % 12) + (m[3] === 'PM' ? 12 : 0)) * 60 + +m[2] : Infinity
  }
  return list.map(s => s.first_heard).filter(Boolean).sort((a, b) => mins(a) - mins(b))[0] || '—'
}
