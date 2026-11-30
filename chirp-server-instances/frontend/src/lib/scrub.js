// Click or drag along a bar to move playback: mouse, pen and touch.
// Spread the result on the bar: <div {...scrub(f => seek(f * length))}/>.
// `onSeek` gets a fraction 0–1, at most once a frame while dragging.
// A mostly vertical swipe on a phone still scrolls the page (touch-action
// pan-y hands it to the browser, which cancels the drag).
export function scrub(onSeek, { onStart, onEnd } = {}) {
  return {
    style: { touchAction: 'pan-y', cursor: 'pointer' },
    onClick: e => e.stopPropagation(),
    onPointerDown(e) {
      if (e.button > 0 || !onSeek) return
      e.stopPropagation()
      const el = e.currentTarget
      const at = ev => {
        const r = el.getBoundingClientRect()
        return r.width > 0 ? Math.min(1, Math.max(0, (ev.clientX - r.left) / r.width)) : 0
      }
      let last = at(e)
      let frame = 0
      try { el.setPointerCapture(e.pointerId) } catch { /* old browser: drag still works inside the bar */ }
      onStart?.()
      onSeek(last)
      const move = ev => {
        last = at(ev)
        if (!frame) frame = requestAnimationFrame(() => { frame = 0; onSeek(last) })
      }
      const end = () => {
        el.removeEventListener('pointermove', move)
        el.removeEventListener('pointerup', end)
        el.removeEventListener('pointercancel', end)
        if (frame) { cancelAnimationFrame(frame); frame = 0; onSeek(last) }
        onEnd?.()
      }
      el.addEventListener('pointermove', move)
      el.addEventListener('pointerup', end)
      el.addEventListener('pointercancel', end)
    },
  }
}
