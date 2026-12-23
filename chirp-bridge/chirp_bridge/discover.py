"""
Find cameras on the home network and their stream addresses (Virtual
Stations, milestone 3). Written for Chirp from scratch.

  discover()                  ONVIF WS-Discovery plus mDNS (_rtsp._tcp,
                              e.g. go2rtc, MediaMTX, some cameras): who
                              answers, with maker, model or stream address
  try_brands(ip, user, pw)    tries the usual RTSP paths for common makers and
                              returns the first that carries audio

  python -m chirp_bridge --discover
  python -m chirp_bridge --find 192.168.1.50 USER PASSWORD
"""
from __future__ import annotations

import re
import socket
import struct
import time
import uuid
from typing import Dict, List, Optional
from urllib.parse import quote, unquote

from .network_source import probe

WSD_ADDR = ("239.255.255.250", 3702)

# Paths by maker, most likely first. {u}/{p} are URL-encoded credentials.
BRAND_PATHS: Dict[str, List[str]] = {
    "reolink": ["rtsp://{u}:{p}@{ip}:554/h264Preview_01_main", "rtsp://{u}:{p}@{ip}:554/Preview_01_main"],
    "tapo": ["rtsp://{u}:{p}@{ip}:554/stream1", "rtsp://{u}:{p}@{ip}:554/stream2"],
    "hikvision": ["rtsp://{u}:{p}@{ip}:554/Streaming/Channels/101", "rtsp://{u}:{p}@{ip}:554/Streaming/Channels/102"],
    "dahua": ["rtsp://{u}:{p}@{ip}:554/cam/realmonitor?channel=1&subtype=0"],
    "amcrest": ["rtsp://{u}:{p}@{ip}:554/cam/realmonitor?channel=1&subtype=0"],
    "axis": ["rtsp://{u}:{p}@{ip}:554/axis-media/media.amp?audio=1"],
    "wyze": ["rtsp://{u}:{p}@{ip}:554/live"],
    "generic": ["rtsp://{u}:{p}@{ip}:554/stream1", "rtsp://{u}:{p}@{ip}:554/live", "rtsp://{u}:{p}@{ip}:554/"],
}
ALIASES = {"tp-link": "tapo", "hikvision": "hikvision", "hik": "hikvision", "dahua": "dahua",
           "amcrest": "amcrest", "lorex": "dahua", "reolink": "reolink", "axis": "axis", "wyze": "wyze",
           "thingino": "wyze"}

_PROBE = """<?xml version="1.0" encoding="UTF-8"?>
<e:Envelope xmlns:e="http://www.w3.org/2003/05/soap-envelope" xmlns:w="http://schemas.xmlsoap.org/ws/2004/08/addressing"
 xmlns:d="http://schemas.xmlsoap.org/ws/2005/04/discovery" xmlns:dn="http://www.onvif.org/ver10/network/wsdl">
<e:Header><w:MessageID>uuid:{id}</w:MessageID><w:To>urn:schemas-xmlsoap-org:ws:2005:04:discovery</w:To>
<w:Action>http://schemas.xmlsoap.org/ws/2005/04/discovery/Probe</w:Action></e:Header>
<e:Body><d:Probe><d:Types>dn:NetworkVideoTransmitter</d:Types></d:Probe></e:Body></e:Envelope>"""


def brand_of(text: str) -> Optional[str]:
    t = (text or "").lower()
    for k, v in ALIASES.items():
        if k in t:
            return v
    return None


def parse_reply(xml: str, ip: str) -> dict:
    scopes = " ".join(re.findall(r"<[^>]*Scopes[^>]*>(.*?)</[^>]*Scopes>", xml, re.S))
    def scope(kind):
        m = re.search(rf"onvif://www\.onvif\.org/{kind}/(\S+)", scopes)
        return unquote(m.group(1)) if m else None
    name, hw = scope("name"), scope("hardware")
    return {"ip": ip, "name": name, "model": hw, "brand": brand_of(f"{name} {hw} {scopes}")}


MDNS_ADDR = ("224.0.0.251", 5353)
MDNS_SERVICES = ("_rtsp._tcp.local",)


def _qname(name: str) -> bytes:
    return b"".join(bytes([len(p)]) + p.encode() for p in name.split(".")) + b"\0"


def _read_name(buf: bytes, i: int, depth: int = 0):
    """DNS name at i (with compression pointers). Returns (name, next_i)."""
    labels, jumped, end = [], False, i
    while depth < 20:
        n = buf[i]
        if n == 0:
            i += 1
            break
        if n & 0xC0 == 0xC0:
            ptr = ((n & 0x3F) << 8) | buf[i + 1]
            if not jumped:
                end = i + 2
            jumped, i, depth = True, ptr, depth + 1
            continue
        labels.append(buf[i + 1:i + 1 + n].decode(errors="replace"))
        i += 1 + n
    return ".".join(labels), (end if jumped else i)


def parse_mdns(buf: bytes, ip: str) -> List[dict]:
    """Services in one mDNS answer: instance name, port and path (TXT path=)."""
    try:
        qd, an, ns, ar = struct.unpack("!4H", buf[4:12])
        i = 12
        for _ in range(qd):
            _, i = _read_name(buf, i)
            i += 4
        srv, txt, ptrs, addrs = {}, {}, [], {}
        for _ in range(an + ns + ar):
            name, i = _read_name(buf, i)
            rtype, _cls, _ttl, rdlen = struct.unpack("!HHIH", buf[i:i + 10])
            i += 10
            rd = buf[i:i + rdlen]
            if rtype == 12:                        # PTR -> instance
                ptrs.append(_read_name(buf, i)[0])
            elif rtype == 33:                      # SRV -> port, target
                srv[name] = (struct.unpack("!H", rd[4:6])[0], _read_name(buf, i + 6)[0])
            elif rtype == 16:                      # TXT -> key=value strings
                j, kv = 0, {}
                while j < len(rd):
                    n = rd[j]; item = rd[j + 1:j + 1 + n].decode(errors="replace"); j += 1 + n
                    if "=" in item:
                        k, v = item.split("=", 1); kv[k.lower()] = v
                txt[name] = kv
            elif rtype == 1 and rdlen == 4:        # A
                addrs[name] = socket.inet_ntoa(rd)
            i += rdlen
    except (IndexError, struct.error):
        return []
    out = []
    for inst in set(ptrs) | set(srv):
        if not any(inst.endswith(s) for s in MDNS_SERVICES):
            continue
        port, target = srv.get(inst, (554, ""))
        host = addrs.get(target, ip)
        path = (txt.get(inst, {}).get("path") or "").lstrip("/")
        label = inst.split("._", 1)[0]
        out.append({"ip": host, "name": label, "model": None, "brand": brand_of(label),
                    "url": f"rtsp://{host}:{port}/{path}", "via": "mdns"})
    return out


def discover_mdns(timeout: float = 3.0) -> List[dict]:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
    s.settimeout(0.5)
    found: Dict[str, dict] = {}
    try:
        for svc in MDNS_SERVICES:   # one PTR question, unicast reply requested (QU bit)
            q = struct.pack("!6H", 0, 0, 1, 0, 0, 0) + _qname(svc) + struct.pack("!HH", 12, 0x8001)
            s.sendto(q, MDNS_ADDR)
        end = time.time() + timeout
        while time.time() < end:
            try:
                data, (ip, _) = s.recvfrom(9000)
            except socket.timeout:
                continue
            for d in parse_mdns(data, ip):
                found.setdefault(d["url"], d)
    finally:
        s.close()
    return list(found.values())


def discover(timeout: float = 3.0) -> List[dict]:
    """Cameras and streams on this network: ONVIF and mDNS answers."""
    out = discover_onvif(timeout)
    try:
        out += discover_mdns(timeout)
    except OSError:
        pass
    return out


def discover_onvif(timeout: float = 3.0) -> List[dict]:
    """Cameras that answer an ONVIF probe on this network (one per address)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
    s.settimeout(0.5)
    found: Dict[str, dict] = {}
    try:
        s.sendto(_PROBE.format(id=uuid.uuid4()).encode(), WSD_ADDR)
        end = time.time() + timeout
        while time.time() < end:
            try:
                data, (ip, _) = s.recvfrom(65535)
            except socket.timeout:
                continue
            if ip not in found:
                found[ip] = {**parse_reply(data.decode(errors="replace"), ip), "via": "onvif"}
    finally:
        s.close()
    return sorted(found.values(), key=lambda c: tuple(int(x) for x in c["ip"].split(".")))


def candidate_urls(ip: str, user: str, password: str, brand: Optional[str] = None) -> List[str]:
    u, p = quote(user or "", safe=""), quote(password or "", safe="")
    order = ([brand] if brand in BRAND_PATHS else []) + [b for b in BRAND_PATHS if b != brand]
    out: List[str] = []
    for b in order:
        for t in BRAND_PATHS[b]:
            if not user:
                t = t.replace("{u}:{p}@", "")
            url = t.format(u=u, p=p, ip=ip)
            if url not in out:
                out.append(url)
    return out


def try_brands(ip: str, user: str, password: str, brand: Optional[str] = None, timeout_s: float = 6.0) -> dict:
    """First known path on this camera that delivers audio, or why none did."""
    tried, last = 0, None
    for url in candidate_urls(ip, user, password, brand):
        tried += 1
        r = probe(url, listen_seconds=1.5, timeout_s=timeout_s)
        if r.ok:
            return {"ok": True, "url": url, "result": r.to_dict(), "tried": tried}
        last = r
        if r.error and "user name or password" in r.error:
            break                       # wrong password: every path will say the same
        if r.has_video:                 # right path, audio switched off in the camera
            break
    return {"ok": False, "tried": tried, "result": last.to_dict() if last else None}
