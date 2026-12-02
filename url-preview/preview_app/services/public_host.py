"""SSRF guard: refuse a URL whose host is, or resolves to, a non-public address."""

import ipaddress
import socket
from urllib.parse import urlsplit

from preview_app.utils.errors import BlockedURL


def resolve(host: str) -> list[str]:
    """Every IP address ``host`` resolves to."""
    return [str(info[4][0]) for info in socket.getaddrinfo(host, None)]


def check_public_url(url: str) -> None:
    """Every IP of the URL's host must be public: no localhost, 10.x, Docker names."""
    host = urlsplit(url).hostname
    if not host:
        raise BlockedURL()
    try:
        addresses = resolve(host)
    except OSError:
        # Unknown host: the fetch itself fails with 502.
        return
    # An IPv6 address can carry a zone, e.g. fe80::1%eth0.
    if not all(ipaddress.ip_address(ip.split("%")[0]).is_global for ip in addresses):
        raise BlockedURL()
