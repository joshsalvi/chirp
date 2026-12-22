// Sound level bar for a bridge camera (dBFS from its check-ins).
export default function LevelMeter({ db }) {
  const pct = db == null ? 0 : Math.max(0, Math.min(100, ((db + 80) / 70) * 100))   // -80 dBFS empty, -10 full
  return (
    <span className="inline-flex items-center gap-2" title={db == null ? 'No level yet' : `${db} dBFS`}>
      <span className="w-20 h-1.5 rounded-full bg-surface-600 overflow-hidden">
        <span className="block h-full rounded-full" style={{ width: `${pct}%`, background: db != null && db > -20 ? '#fbbf24' : '#4ade80', transition: 'width .4s' }}/>
      </span>
      <span className="tabular-nums">{db == null ? '–' : `${Math.round(db)} dB`}</span>
    </span>
  )
}

