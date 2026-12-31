// Encrypts a new Pi's password for one station (chirp-device setup_helper.py).
// The server passes it along and can't read it. Needs https.

export const canSeal = () => !!globalThis.crypto?.subtle

export async function seal(publicKey, text) {
  const der = Uint8Array.from(atob(publicKey), c => c.charCodeAt(0))
  const key = await crypto.subtle.importKey('spki', der, { name: 'RSA-OAEP', hash: 'SHA-256' }, false, ['encrypt'])
  const out = await crypto.subtle.encrypt({ name: 'RSA-OAEP' }, key, new TextEncoder().encode(text))
  return btoa(String.fromCharCode(...new Uint8Array(out)))
}
