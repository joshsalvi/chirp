/**
 * Learn: the guides from ourchirp.com/learn, inside the app and laid out like
 * Tech Docs. Text and pictures are bundled (scripts/learn-pages.py writes
 * lib/learnGuides.json and assets/learn/), so nothing is fetched from outside.
 */
import { useEffect, useMemo, useRef } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { GraduationCap, ChevronRight, ExternalLink } from 'lucide-react'
import guides from '../lib/learnGuides.json'

const PICS = Object.fromEntries(
  Object.entries(import.meta.glob('../assets/learn/*.webp', { eager: true, query: '?url', import: 'default' }))
    .map(([path, url]) => [path.split('/').pop().replace('.webp', ''), url]))

export default function Learn() {
  const { slug } = useParams()
  const navigate = useNavigate()
  const top = useRef(null)
  const tab = useRef(null)
  const guide = guides.find(g => g.slug === slug) || guides[0]
  const body = useMemo(() => guide.body
    .replace(/data-pic="([\w-]+)"/g, (_, name) => `src="${PICS[name] || ''}"`)
    .replace(/href="https:/g, 'target="_blank" rel="noopener" href="https:'), [guide])

  useEffect(() => {
    top.current?.scrollIntoView({ block: 'start' })
    const row = tab.current?.parentElement          // on a phone the guides are a row that scrolls sideways
    if (row) row.scrollLeft = tab.current.offsetLeft - row.offsetLeft - 16
  }, [guide.slug])

  // Links between guides stay in the app; "/learn/slug#part" also scrolls there.
  const onClick = (e) => {
    const href = e.target.closest('a')?.getAttribute('href') || ''
    const m = href.match(/^\/learn\/([\w-]+)(?:#([\w-]+))?$/)
    if (!m) return
    e.preventDefault()
    navigate(`/guides/${m[1]}`)
    if (m[2]) setTimeout(() => document.getElementById(m[2])?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 80)
  }

  return (
    <div className="page-root" ref={top}>
      <div className="p-4 sm:p-6 max-w-6xl mx-auto">
        <div className="flex items-center gap-2 mb-5">
          <GraduationCap size={22} style={{ color: 'var(--accent-400)' }}/>
          <h1 className="text-xl font-bold flex-1" style={{ color: 'var(--text-primary)' }}>Learn</h1>
          <a href={`https://ourchirp.com/learn/${guide.slug}`} target="_blank" rel="noopener"
             className="flex items-center gap-1.5 text-xs" style={{ color: 'var(--text-tertiary)' }}>
            On the website <ExternalLink size={12}/>
          </a>
        </div>

        <div className="flex flex-col md:flex-row gap-5">
          <nav aria-label="Guides" className="md:w-60 flex-shrink-0 flex md:flex-col gap-1 overflow-x-auto md:overflow-visible pb-2 md:pb-0">
            {guides.map(g => {
              const on = g.slug === guide.slug
              return (
                <button key={g.slug} ref={on ? tab : undefined} onClick={() => navigate(`/guides/${g.slug}`)} aria-current={on ? 'page' : undefined}
                        className="flex items-center justify-between gap-1.5 px-3 py-2 rounded-lg text-sm text-left whitespace-nowrap md:whitespace-normal flex-shrink-0"
                        style={{
                          background: on ? 'var(--bg-raised)' : 'transparent',
                          color: on ? 'var(--accent-400)' : 'var(--text-secondary)',
                          fontWeight: on ? 600 : 400,
                        }}>
                  {g.title}
                  {on && <ChevronRight size={14} className="hidden md:block"/>}
                </button>
              )
            })}
          </nav>

          <article className="learn-guide flex-1 min-w-0 rounded-2xl p-5 sm:p-7" onClick={onClick}
                   style={{ background: 'var(--bg-card)', border: '1px solid var(--border-subtle)' }}>
            <h2 className="title">{guide.title}</h2>
            <p className="lede" dangerouslySetInnerHTML={{ __html: guide.lede }}/>
            <div dangerouslySetInnerHTML={{ __html: body }}/>
          </article>
        </div>
      </div>
    </div>
  )
}
