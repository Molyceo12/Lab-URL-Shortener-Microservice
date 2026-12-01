"""Checks for the long URL."""

import ipaddress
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
    if host == "localhost" or host.endswith(".localhost") or _is_private_ip(host):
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


def _is_private_ip(host: str) -> bool:
    """True for an IP address that isn't on the public internet (127.0.0.1, 10.x)."""
    try:
        return not ipaddress.ip_address(host).is_global
    except ValueError:
        return False
