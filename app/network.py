from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlencode


def discover_lan_ipv4() -> str:
    """Return the most likely private IPv4 address for this computer."""

    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # UDP connect selects an interface without transmitting application data.
        probe.connect(("192.0.2.1", 80))
        candidate = str(probe.getsockname()[0])
        if candidate and candidate != "0.0.0.0":
            return candidate
    except OSError:
        pass
    finally:
        probe.close()

    try:
        addresses = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
    except OSError:
        return "127.0.0.1"

    fallback = "127.0.0.1"
    for entry in addresses:
        candidate = str(entry[4][0])
        try:
            parsed = ipaddress.ip_address(candidate)
        except ValueError:
            continue

        if parsed.is_private and not parsed.is_loopback:
            return candidate
        if not parsed.is_loopback:
            fallback = candidate

    return fallback


def build_pairing_url(host: str, port: int, token: str) -> str:
    query = urlencode({"token": token})
    return f"http://{host}:{port}/?{query}"
