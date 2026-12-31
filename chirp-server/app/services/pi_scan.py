"""
Finds Raspberry Pis on this machine's own network.

Knocks on port 22 at every address. That fills the system's neighbour table,
which gives each device's network-card address, and SSH says what system it
runs. A Pi is known by its card's registered prefix. Boards newer than this
list still show up, as "maybe", because Raspberry Pi OS greets as Debian.

Same file in chirp-device/chirp/pi_scan.py and in both servers'
app/services/pi_scan.py (tests/test_stations.py checks).
"""
import ipaddress
import socket
from concurrent.futures import ThreadPoolExecutor
from typing import List, Optional

# Every block registered to Raspberry Pi (IEEE, December 2026).
PI_MACS = ("b8:27:eb", "dc:a6:32", "e4:5f:01", "28:cd:c1", "d8:3a:dd", "2c:cf:67", "88:a2:9e", "98:fe:54",
           "f0:40:af:9", "8c:1f:64:34:a")
PI_SYSTEMS = ("debian", "raspbian")


def local_ip() -> Optional[str]:
    """This machine's address on the network that leads outside."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))   # nothing is sent
            ip = s.getsockname()[0]
        except OSError:
            return None
    return ip if ipaddress.ip_address(ip).is_private and not ip.startswith("127.") else None


def network_of(ip: str) -> ipaddress.IPv4Network:
    return ipaddress.ip_network(f"{ip}/24", strict=False)


def greeting(ip: str, port: int = 22, timeout: float = 1.5) -> str:
    """What SSH says first; empty when there's no SSH."""
    try:
        with socket.create_connection((ip, port), timeout=timeout) as s:
            s.settimeout(timeout)
            said = s.recv(200).decode(errors="replace").strip()
            return said if said.startswith("SSH-") else ""
    except OSError:
        return ""


def neighbours(arp: str = "/proc/net/arp") -> dict:
    """{address: network-card address} this machine has talked to."""
    out = {}
    try:
        with open(arp) as f:
            for line in f.read().splitlines()[1:]:
                p = line.split()
                if len(p) >= 4 and p[2] != "0x0":
                    out[p[0]] = p[3].lower()
    except OSError:
        pass
    return out


def name_of(ip: str) -> Optional[str]:
    try:
        return socket.gethostbyaddr(ip)[0]
    except OSError:
        return None


def find_pis(ip: Optional[str] = None) -> List[dict]:
    """[{ip, hostname, ssh, sure}], certain ones first."""
    ip = ip or local_ip()
    if not ip:
        return []
    hosts = [str(h) for h in network_of(ip).hosts() if str(h) != ip]
    with ThreadPoolExecutor(64) as pool:
        said = dict(zip(hosts, pool.map(greeting, hosts)))
        missed = [h for h in hosts if not said[h] and neighbours().get(h, "").startswith(PI_MACS)]
        said.update(zip(missed, pool.map(lambda h: greeting(h, timeout=4), missed)))   # slow Wi-Fi: ask again
        cards = neighbours()
        sure = {h for h in hosts if cards.get(h, "").startswith(PI_MACS)}
        pis = [h for h in hosts if h in sure or any(w in said[h].lower() for w in PI_SYSTEMS)]
        names = dict(zip(pis, pool.map(name_of, pis)))
    return sorted(({"ip": h, "hostname": names[h], "ssh": bool(said[h]), "sure": h in sure} for h in pis), key=lambda d: not d["sure"])
