import { useState, useEffect, useRef } from 'react'

// Must exactly match chirp-device/chirp/ble_provisioning.py's UUIDs —
// this is how the app finds and talks to the right service on the Pi.
const SETUP_SERVICE_UUID = '7e9a9a00-9d1c-4a3a-8f5e-9b6c7d8e9f01'
const NETWORKS_CHAR_UUID = '7e9a9a01-9d1c-4a3a-8f5e-9b6c7d8e9f01'
const CREDENTIALS_CHAR_UUID = '7e9a9a02-9d1c-4a3a-8f5e-9b6c7d8e9f01'
const STATUS_CHAR_UUID = '7e9a9a03-9d1c-4a3a-8f5e-9b6c7d8e9f01'

// Gives a station with Chirp installed but no network its Wi-Fi details over
// Bluetooth (chirp-device/chirp/ble_provisioning.py). Works in the Chirp app
// and in browsers with Web Bluetooth (Chrome and Edge); Safari has none.
export default function BleDeviceSetup() {
  const [supported, setSupported] = useState(null)  // null = still checking
  const [step, setStep] = useState('idle')  // idle | scanning | connecting | connected | picking | sending | done | error
  const [networks, setNetworks] = useState([])
  const [selectedSsid, setSelectedSsid] = useState('')
  const [password, setPassword] = useState('')
  const [statusText, setStatusText] = useState('')
  const [errorText, setErrorText] = useState('')
  const deviceIdRef = useRef(null)
  const bleRef = useRef(null)

  useEffect(() => {
    (async () => {
      try {
        const { Capacitor } = await import('@capacitor/core')
        setSupported(Capacitor.isNativePlatform() || !!navigator.bluetooth)
      } catch (e) {
        setSupported(!!navigator.bluetooth)
      }
    })()
  }, [])

  const startScan = async () => {
    setErrorText('')
    setStep('scanning')
    try {
      const { BleClient } = await import('@capacitor-community/bluetooth-le')
      bleRef.current = BleClient
      await BleClient.initialize()

      // requestDevice shows the OS's own device picker, pre-filtered to
      // only devices advertising our setup service — the person just
      // taps the one result rather than us building a custom scan list.
      const device = await BleClient.requestDevice({
        services: [SETUP_SERVICE_UUID],
        name: 'Chirp Setup',
      })

      deviceIdRef.current = device.deviceId
      setStep('connecting')
      await BleClient.connect(device.deviceId, () => {
        // Disconnect callback — the Pi tears down advertising once
        // credentials are successfully applied (see ble_provisioning.py),
        // so an unexpected disconnect here after we've already sent
        // credentials is actually the success path, not a failure.
        if (step !== 'done') {
          setStep(prev => (prev === 'sending' ? prev : 'idle'))
        }
      })

      const networksRaw = await BleClient.read(device.deviceId, SETUP_SERVICE_UUID, NETWORKS_CHAR_UUID)
      const networksJson = new TextDecoder().decode(networksRaw)
      const list = JSON.parse(networksJson)
      setNetworks(Array.isArray(list) ? list : [])
      setStep('picking')

      // Subscribe to status updates now, before sending credentials, so
      // we don't miss the "connecting" -> "connected"/"failed" transition
      await BleClient.startNotifications(
        device.deviceId, SETUP_SERVICE_UUID, STATUS_CHAR_UUID,
        (value) => {
          const text = new TextDecoder().decode(value)
          setStatusText(text)
          if (text === 'connected') setStep('done')
          else if (text.startsWith('failed')) {
            setStep('error')
            setErrorText(text.replace(/^failed:\s*/, '') || "That didn't work. Check the password and try again.")
          }
        }
      )
    } catch (e) {
      setStep('error')
      setErrorText(e?.message || "Couldn't find a station. Switch it off and on, wait a minute, and try again.")
    }
  }

  const sendCredentials = async () => {
    if (!selectedSsid || !deviceIdRef.current || !bleRef.current) return
    setStep('sending')
    setErrorText('')
    try {
      const payload = JSON.stringify({ ssid: selectedSsid, password })
      const bytes = new TextEncoder().encode(payload)
      await bleRef.current.write(
        deviceIdRef.current, SETUP_SERVICE_UUID, CREDENTIALS_CHAR_UUID,
        new DataView(bytes.buffer)
      )
      // Actual success/failure arrives via the status notification
      // subscribed to during startScan — this just confirms the write
      // itself went through, not that the Pi actually connected yet.
    } catch (e) {
      setStep('error')
      setErrorText(e?.message || "Couldn't send the Wi-Fi details. Move closer and try again.")
    }
  }

  const reset = () => {
    setStep('idle')
    setNetworks([])
    setSelectedSsid('')
    setPassword('')
    setStatusText('')
    setErrorText('')
    if (deviceIdRef.current && bleRef.current) {
      bleRef.current.disconnect(deviceIdRef.current).catch(() => {})
    }
    deviceIdRef.current = null
  }

  if (supported === null) return null  // still checking, avoid a flash of the wrong state

  if (!supported) {
    return (
      <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>
        This browser can't use Bluetooth. Open Chirp in the iPhone app, or in Chrome or Edge on a computer or Android phone, and stand near the station.
      </p>
    )
  }

  return (
    <div className="space-y-4">
      <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>
        Stand within a few feet of the station. For the first half hour after it's switched on without a network, it shows up over Bluetooth as Chirp Setup.
      </p>

      {step === 'idle' && (
        <button onClick={startScan} className="btn-primary w-full py-2.5">
          Find the station
        </button>
      )}

      {(step === 'scanning' || step === 'connecting') && (
        <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>
          {step === 'scanning' ? 'Looking for a station…' : 'Connecting…'}
        </p>
      )}

      {step === 'picking' && (
        <div className="space-y-3">
          <div>
            <label className="text-xs font-semibold uppercase tracking-widest" style={{ color: 'var(--text-tertiary)' }}>
              Wi-Fi network
            </label>
            <select className="input w-full mt-1" value={selectedSsid} onChange={e => setSelectedSsid(e.target.value)}>
              <option value="">Select a network…</option>
              {networks.map(ssid => <option key={ssid} value={ssid}>{ssid}</option>)}
            </select>
          </div>
          <div>
            <label className="text-xs font-semibold uppercase tracking-widest" style={{ color: 'var(--text-tertiary)' }}>
              Password
            </label>
            <input type="password" className="input w-full mt-1" value={password}
                   onChange={e => setPassword(e.target.value)} placeholder="Wi-Fi password"/>
          </div>
          <button onClick={sendCredentials} disabled={!selectedSsid} className="btn-primary w-full py-2.5 disabled:opacity-40">
            Connect
          </button>
        </div>
      )}

      {step === 'sending' && (
        <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>
          Sending{statusText ? `: ${statusText}` : '…'}
        </p>
      )}

      {step === 'done' && (
        <div>
          <p className="text-sm" style={{ color: '#4ade80' }}>
            It's on your Wi-Fi. It shows up in Devices within a minute.
          </p>
          <button onClick={reset} className="text-xs mt-3 underline" style={{ color: 'var(--text-tertiary)' }}>
            Set up another one
          </button>
        </div>
      )}

      {step === 'error' && (
        <div>
          <p className="text-sm" style={{ color: '#f87171' }}>{errorText}</p>
          <button onClick={reset} className="btn-secondary mt-3">Try again</button>
        </div>
      )}
    </div>
  )
}
