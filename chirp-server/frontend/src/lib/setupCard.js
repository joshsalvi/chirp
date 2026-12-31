// The two files that set up a blank Raspberry Pi on its first start.
// Raspberry Pi OS reads them from the SD card's boot partition (cloud-init).
// They're made in the browser: the Wi-Fi password never goes to the server.

const q = (v) => JSON.stringify(String(v))   // a JSON string is a valid YAML string

export function hostnameFrom(name) {
  return (name || '').toLowerCase().normalize('NFKD').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 40) || 'chirp-station'
}

export const okUsername = (u) => /^[a-z][a-z0-9_-]{0,30}$/.test(u)

export function userData({ name, username, password, timezone, command }) {
  // Retries, because Wi-Fi can take a minute on the first start.
  const run = command.replace('curl -fsSL ', 'curl -fsSL --retry 40 --retry-delay 10 --retry-all-errors ')
  return `#cloud-config
# Made by Chirp. Sets up this Raspberry Pi as a listening station on its first start.
hostname: ${hostnameFrom(name)}
manage_etc_hosts: true
${timezone ? `timezone: ${q(timezone)}\n` : ''}users:
  - name: ${username}
    groups: [users, adm, sudo, audio, plugdev, netdev, gpio, i2c, spi, video, render, dialout]
    shell: /bin/bash
    lock_passwd: false
    plain_text_passwd: ${q(password)}
    sudo: ALL=(ALL) NOPASSWD:ALL
enable_ssh: true
ssh_pwauth: true
runcmd:
  - [systemctl, enable, --now, ssh]
  - [systemd-run, --unit=chirp-setup, su, "-", ${username}, -c, ${q(run)}]
`
}

export function networkConfig({ ssid, wifiPassword, country }) {
  const wifi = ssid ? `  renderer: NetworkManager
  wifis:
    wlan0:
      dhcp4: true
      regulatory-domain: ${q((country || 'US').toUpperCase())}
      access-points:
        ${q(ssid)}:${wifiPassword ? `\n          password: ${q(wifiPassword)}` : ' {}'}
      optional: true
` : ''
  return `network:
  version: 2
  ethernets:
    eth0:
      dhcp4: true
      optional: true
${wifi}`
}

export function save(filename, text) {
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([text], { type: 'application/octet-stream' }))
  a.download = filename
  document.body.appendChild(a); a.click(); a.remove()
  setTimeout(() => URL.revokeObjectURL(a.href), 5000)
}
