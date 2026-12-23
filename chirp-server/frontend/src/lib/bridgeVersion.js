// Newest Chirp Network Bridge (chirp-bridge/chirp_bridge/bridge.py __version__).
// Bump with each bridge release; stations report it as "bridge X.Y.Z".
export const BRIDGE_LATEST = '0.6.1'

const parts = v => String(v || '').split('.').map(n => parseInt(n, 10) || 0)

// -1, 0 or 1, comparing dotted versions numerically (0.10.0 is newer than 0.9.9).
export function compareVersions(a, b) {
  const x = parts(a), y = parts(b)
  for (let i = 0; i < Math.max(x.length, y.length); i++) {
    if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) < (y[i] || 0) ? -1 : 1
  }
  return 0
}
