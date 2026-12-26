"""Optional phone access over the home Wi-Fi. Off by default; the user switches it on.

While it is on, the laptop also answers on its private Wi-Fi address. A phone must enter a
6-digit code shown on the laptop, then gets a cookie. Only private-network addresses are
accepted, and the Host header must be such an address too (blocks DNS-rebinding tricks).
"""
import hmac
import ipaddress
import re
import secrets
import socket
import threading
import time
from typing import Protocol

COOKIE = "dayroll_phone"
MAX_WRONG_CODES = 5
LOCKOUT_SECONDS = 30
# Things that open a window on the laptop, or change phone access itself: laptop only.
LAPTOP_ONLY = re.compile(r"^/api/(pick-folder|model/download|phone(?:/(?!pair$).*)?)$|/open(-folder)?$")
# What an unpaired phone may fetch: the pairing page, its script and the look of the app.
OPEN_TO_UNPAIRED = re.compile(r"^(/|/api/phone/pair|/static/(css|img)/.+|/static/js/pair\.js)$")


class LanListener(Protocol):
    def start(self) -> str: ...
    def stop(self) -> None: ...


def parse_ip(text: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    try:
        return ipaddress.ip_address(text.strip("[]"))
    except ValueError:
        return None


def is_remote(client_host: str | None) -> bool:
    """True for a real network address that isn't this computer. (No address at all = in-process test.)"""
    ip = parse_ip(client_host or "")
    return ip is not None and not ip.is_loopback


def is_private_network(text: str) -> bool:
    ip = parse_ip(text)
    return ip is not None and ip.is_private and not ip.is_loopback and not ip.is_unspecified


def host_name(host_header: str) -> str:
    """The Host header without its port: '192.168.1.5:8765' -> '192.168.1.5', '[::1]:80' -> '::1'."""
    host = host_header.strip()
    if host.startswith("["):
        return host[1:].split("]", 1)[0]
    return host.rsplit(":", 1)[0] if host.count(":") == 1 else host


def find_lan_ip() -> str | None:
    """This computer's Wi-Fi/LAN address. Connecting a UDP socket sends nothing; it only picks a route."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("10.255.255.255", 1))
            ip = probe.getsockname()[0]
        except OSError:
            return None
    return ip if is_private_network(ip) else None


class PhoneAccess:
    """Switch, pairing code and paired phones. Lives in memory only: restarting Dayroll switches it off."""

    def __init__(self, lan: LanListener | None = None) -> None:
        self._lan = lan
        self._lock = threading.Lock()
        self._enabled = False
        self._url: str | None = None
        self._code = ""
        self._sessions: set[str] = set()
        self._wrong = 0
        self._locked_until = 0.0

    def state(self) -> dict:
        with self._lock:
            return self._state()

    def _state(self) -> dict:
        return {"enabled": self._enabled, "url": self._url,
                "code": self._code if self._enabled else None, "phones": len(self._sessions)}

    @property
    def enabled(self) -> bool:
        return self._enabled

    def enable(self) -> dict:
        with self._lock:
            if not self._enabled:
                self._url = self._lan.start() if self._lan else None
                self._new_code()
                self._enabled = True
            return self._state()

    def disable(self) -> dict:
        with self._lock:
            if self._enabled and self._lan:
                self._lan.stop()
            self._enabled, self._url, self._code = False, None, ""
            self._sessions.clear()
            return self._state()

    def pair(self, code: str) -> str | None:
        """A cookie value if the code is right. Too many wrong tries lock pairing and change the code."""
        with self._lock:
            now = time.monotonic()
            if not self._enabled or now < self._locked_until:
                return None
            if hmac.compare_digest(code.strip().encode(), self._code.encode()):
                self._wrong = 0
                token = secrets.token_urlsafe(32)
                self._sessions.add(token)
                return token
            self._wrong += 1
            if self._wrong >= MAX_WRONG_CODES:
                self._new_code()
                self._locked_until = now + LOCKOUT_SECONDS
            return None

    def is_paired(self, token: str | None) -> bool:
        if not token:
            return False
        with self._lock:
            return self._enabled and any(hmac.compare_digest(token.encode(), known.encode())
                                         for known in self._sessions)

    def locked(self) -> bool:
        return time.monotonic() < self._locked_until

    def _new_code(self) -> None:
        self._code = f"{secrets.randbelow(1_000_000):06d}"
        self._wrong = 0
