"""
Setting up another Raspberry Pi on this station's network, when an admin
asks for it on the Devices page. For sites the server can't reach into,
such as ourchirp.com.

The heartbeat reply can carry {"task": {...}}:

  find     looks for Raspberry Pis on this network and answers with the
           list and a public key made for this one setup
  install  signs in to one of them over SSH and starts Chirp's setup there

The new Pi's password is encrypted in the admin's browser with that public
key. The server only passes it along; the private key stays in this
process's memory and is dropped after the setup or after half an hour.

Only private addresses on this station's own network are accepted. Uses the
system's ssh and openssl, so there's nothing extra to install. Turn it off
with  setup_helper: {enabled: false}  in config.yaml.
"""
import base64
import ipaddress
import logging
import os
import re
import shutil
import socket
import subprocess
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, List, Optional

logger = logging.getLogger("chirp.setup_helper")

# Raspberry Pi's registered network-card prefixes.
PI_MACS = ("b8:27:eb", "dc:a6:32", "e4:5f:01", "28:cd:c1", "d8:3a:dd", "2c:cf:67", "88:a2:9e")
KEY_SECONDS = 30 * 60
FOLLOW_SECONDS = 60 * 60
USER_RE = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")
FILE_RE = re.compile(r"^[a-z]+\.sh$")


class Problem(Exception):
    """Something to show the admin as it is."""


def _port_open(ip: str, port: int = 22, timeout: float = 1.2) -> bool:
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            return True
    except OSError:
        return False


def _name(ip: str) -> Optional[str]:
    try:
        return socket.gethostbyaddr(ip)[0]
    except OSError:
        return None


def neighbours(arp: str = "/proc/net/arp") -> dict:
    """{address: network-card address} this machine has talked to."""
    out = {}
    with open(arp) as f:
        for line in f.read().splitlines()[1:]:
            p = line.split()
            if len(p) >= 4 and p[2] != "0x0":
                out[p[0]] = p[3].lower()
    return out


def network_of(local_ip: str) -> ipaddress.IPv4Network:
    return ipaddress.ip_network(f"{local_ip}/24", strict=False)


def find_pis(local_ip: str) -> List[dict]:
    """Trying port 22 on every address also fills the neighbour table, which
    then tells which of them are Raspberry Pis."""
    hosts = [str(h) for h in network_of(local_ip).hosts() if str(h) != local_ip]
    with ThreadPoolExecutor(64) as pool:
        ssh = dict(zip(hosts, pool.map(_port_open, hosts)))
        known = neighbours()
        pis = [h for h in hosts if known.get(h, "").startswith(PI_MACS)]
        names = dict(zip(pis, pool.map(_name, pis)))
    return [{"ip": h, "hostname": names[h], "ssh": ssh[h]} for h in pis]


def check_target(ip: str, local_ip: str) -> str:
    try:
        a = ipaddress.ip_address(str(ip).strip())
    except ValueError:
        raise Problem("That isn't an IP address.")
    if a.version != 4 or not a.is_private or a not in network_of(local_ip) or str(a) == local_ip:
        raise Problem("That address isn't another device on this station's network.")
    return str(a)


class OneTimeKey:
    """An RSA key from the system's openssl, held in memory."""

    def __init__(self):
        self.made = time.monotonic()
        self._private = self._openssl("genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048")
        self.public = base64.b64encode(self._openssl("pkey", "-pubout", "-outform", "DER", input=self._private)).decode()

    @staticmethod
    def _openssl(*args, input: bytes = b"") -> bytes:
        r = subprocess.run(["openssl", *args], input=input, capture_output=True, timeout=60)
        if r.returncode:
            raise RuntimeError("openssl: " + r.stderr.decode(errors="replace")[-200:])
        return r.stdout

    def fresh(self) -> bool:
        return time.monotonic() - self.made < KEY_SECONDS

    def open(self, secret: str) -> str:
        with tempfile.NamedTemporaryFile() as f:   # still encrypted
            f.write(base64.b64decode(secret, validate=True))
            f.flush()
            return self._openssl("pkeyutl", "-decrypt", "-inkey", "/dev/stdin", "-in", f.name,
                                 "-pkeyopt", "rsa_padding_mode:oaep", "-pkeyopt", "rsa_oaep_md:sha256",
                                 "-pkeyopt", "rsa_mgf1_md:sha256", input=self._private).decode()


class Ssh:
    """One signed-in connection, shared by several commands. The password
    reaches ssh through its environment, never a command line or a file."""

    def __init__(self, ip: str, user: str, password: str, port: int = 22):
        self.dir = tempfile.mkdtemp(prefix="chirp-ssh-")
        ask = os.path.join(self.dir, "ask")
        with open(ask, "w") as f:
            f.write('#!/bin/sh\nprintf "%s\\n" "$CHIRP_SSH_PW"\n')
        os.chmod(ask, 0o700)
        self.env = {**os.environ, "CHIRP_SSH_PW": password, "SSH_ASKPASS": ask, "SSH_ASKPASS_REQUIRE": "force",
                    "DISPLAY": os.environ.get("DISPLAY") or ":0", "LC_ALL": "C"}
        self.base = ["ssh", "-p", str(port)]
        for o in ("StrictHostKeyChecking=no", "UserKnownHostsFile=/dev/null", "GlobalKnownHostsFile=/dev/null", "LogLevel=ERROR",
                  "PubkeyAuthentication=no", "PreferredAuthentications=password,keyboard-interactive", "NumberOfPasswordPrompts=1",
                  "ConnectTimeout=12", "ServerAliveInterval=15", "ServerAliveCountMax=4",
                  "ControlMaster=auto", f"ControlPath={self.dir}/c", "ControlPersist=120"):
            self.base += ["-o", o]
        self.to = f"{user}@{ip}"

    def run(self, command: str, stdin: str = "", timeout: int = 40) -> str:
        # Output goes to files: the shared connection stays open in the
        # background and would keep a pipe from ever ending.
        with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
            r = subprocess.run([*self.base, self.to, command], input=stdin.encode(), stdout=out, stderr=err,
                               env=self.env, timeout=timeout, start_new_session=True)
            out.seek(0); err.seek(0)
            said = err.read().decode(errors="replace").strip()
            if r.returncode == 255:
                if "denied" in said.lower():
                    raise Problem("The Pi didn't accept that username and password.")
                raise Problem("Couldn't sign in to the Pi over SSH. Check that it's on and that SSH is turned on.")
            if r.returncode:
                raise Problem(said[-200:] or "A setup step didn't work on the Pi.")
            return out.read().decode(errors="replace")

    def close(self) -> None:
        self.env.pop("CHIRP_SSH_PW", None)
        try:
            subprocess.run([*self.base, "-O", "exit", self.to], capture_output=True, timeout=10, env=self.env)
        except (OSError, subprocess.SubprocessError):
            pass
        shutil.rmtree(self.dir, ignore_errors=True)


class SetupHelper:
    def __init__(self, report: Callable[[str, dict], bool], local_ip: Callable[[], Optional[str]], enabled: bool = True):
        self._report, self._local_ip, self.enabled = report, local_ip, enabled
        self._key: Optional[OneTimeKey] = None
        self._seen: Optional[str] = None
        self._busy = threading.Lock()
        self._until = 0.0   # check in more often until then

    def in_a_hurry(self) -> bool:
        """An admin is waiting at the Devices page."""
        return time.monotonic() < self._until

    def take(self, task: Optional[dict]) -> None:
        """From the heartbeat reply, which repeats a task until it's been answered."""
        if self._key and not self._key.fresh():
            self._key = None
        if not task or not task.get("id") or task["id"] == self._seen or not self._busy.acquire(blocking=False):
            return
        self._seen = task["id"]
        threading.Thread(target=self._work, args=(task,), name="SetupHelper", daemon=True).start()

    def _work(self, task: dict) -> None:
        tid = task["id"]
        try:
            if not self.enabled:
                raise Problem("Setting up other stations is turned off in this station's config.yaml.")
            do = {"find": self._find, "install": self._install}.get(task.get("kind"))
            if not do:
                raise Problem("This station doesn't know how to do that. Update it first.")
            self._until = time.monotonic() + 10 * 60
            self._report(tid, {"state": "running"})
            do(tid, task)
        except Problem as e:
            self._report(tid, {"state": "failed", "error": str(e)})
        except Exception as e:  # noqa: BLE001
            logger.warning("Setup task failed: %s", e)
            self._report(tid, {"state": "failed", "error": f"The station couldn't do that ({type(e).__name__})."})
        finally:
            self._busy.release()

    def _here(self) -> str:
        ip = self._local_ip()
        if not ip or not ipaddress.ip_address(ip).is_private:
            raise Problem("This station couldn't tell which network it's on.")
        return ip

    def _find(self, tid: str, task: dict) -> None:
        for need in ("ssh", "openssl"):
            if not shutil.which(need):
                raise Problem(f"This station is missing the {need} program.")
        found = find_pis(self._here())
        self._key = OneTimeKey()
        self._report(tid, {"state": "done", "found": found, "public_key": self._key.public})
        logger.info("Looked for Raspberry Pis for the Devices page: %d found", len(found))

    def _install(self, tid: str, task: dict) -> None:
        ip, user = check_target(task.get("ip", ""), self._here()), str(task.get("username", ""))
        files = task.get("files") or {}
        if not USER_RE.match(user):
            raise Problem("That username can't be right for a Raspberry Pi.")
        if not files or not all(FILE_RE.match(n) for n in files):
            raise Problem("The server sent a setup this station doesn't understand.")
        key, self._key = self._key, None
        if not key or not key.fresh():
            raise Problem("That took too long, so the sign-in was thrown away. Look for the Pi again.")
        try:
            password = key.open(task.get("secret", ""))
        except Exception:  # noqa: BLE001
            raise Problem("The password didn't arrive in one piece. Look for the Pi again.")
        if not password or "\n" in password:
            raise Problem("Enter the password you set for the Pi.")
        ssh = Ssh(ip, user, password)
        try:
            arch = ssh.run("uname -m").strip()
            if arch not in ("aarch64", "arm64", "x86_64"):
                raise Problem(f"This Pi runs a 32-bit system ({arch}). Chirp needs Raspberry Pi OS (64-bit).")
            ssh.run('umask 077; mkdir -p "$HOME/.chirp-setup"; cat > "/dev/shm/chirp-setup-$(id -u).pw"', password + "\n")
            for name, text in files.items():
                ssh.run(f'umask 077; cat > "$HOME/.chirp-setup/{name}"', text)
            ssh.run('cd "$HOME/.chirp-setup" && : > log && (setsid nohup bash start.sh > log 2>&1 < /dev/null &)')
            self._report(tid, {"state": "running", "started": True, "log": ""})
            logger.info("Started Chirp's setup on %s", ip)
            self._follow(tid, ssh)
        finally:
            ssh.close()

    def _follow(self, tid: str, ssh: Ssh) -> None:
        """Passes the setup's log on. It keeps going on the Pi without us."""
        end, misses = time.monotonic() + FOLLOW_SECONDS, 0
        while time.monotonic() < end:
            time.sleep(6)
            try:
                log = ssh.run('tail -c 12000 "$HOME/.chirp-setup/log"')
                misses = 0
            except (Problem, subprocess.SubprocessError, OSError):
                misses += 1
                if misses >= 5:
                    self._report(tid, {"state": "unknown", "error": "Lost touch with the Pi. The setup keeps going there; the station shows up here when it's done."})
                    return
                continue
            self._report(tid, {"state": "running", "started": True, "log": log})
            if "CHIRP-DONE" in log or "CHIRP-FAILED" in log:
                return
        self._report(tid, {"state": "failed", "error": "It's still going after an hour. Look at ~/.chirp-setup/log on the Pi."})
