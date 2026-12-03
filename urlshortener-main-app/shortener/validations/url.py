"""Checks for the long URL."""

import ipaddress
import socket
from typing import Any
from urllib.parse import urlsplit

from rest_framework import serializers

from shortener.models import ShortURL
from url_shortener.exceptions import Conflict


def check_public_url(value: str, request: Any) -> None:
    """Only public web links: http or https, not a local or private address,
    and not one of our own short links (that would redirect in a loop)."""
    parts = urlsplit(value)
    if parts.scheme.lower() not in {"http", "https"}:
        raise serializers.ValidationError("Only http and https links are allowed.")
    host = (parts.hostname or "").lower()
    if host == "localhost" or host.endswith(".localhost") or _is_private_host(host):
        raise serializers.ValidationError("Local or private addresses are refused.")
    if request is not None and host == request.get_host().split(":")[0].lower():
        raise serializers.ValidationError("This is already a short link.")


def check_not_duplicate(instance: ShortURL | None, url: str | None) -> None:
    """On update, a long URL the owner already has on another row → 409."""
    if instance is None or url is None:
        return
    same = ShortURL.objects.filter(owner=instance.owner, original_url=url)
    if same.exclude(pk=instance.pk).exists():
        raise Conflict("You already have a short URL for this long URL.")


def resolve(host: str) -> list[str]:
    """Every IP address ``host`` resolves to (an IP literal resolves to itself)."""
    return [str(info[4][0]) for info in socket.getaddrinfo(host, None)]


def _is_private_host(host: str) -> bool:
    """True if the host is, or resolves to, a non-public address.

    Names like ``localtest.me`` or ``127.0.0.1.nip.io`` look public but point at
    127.0.0.1, so the name is resolved and every address must be public.
    """
    try:
        addresses = resolve(host)
    except OSError:
        return False  # unknown host: nothing to reach
    return not all(ipaddress.ip_address(ip.split("%")[0]).is_global for ip in addresses)
