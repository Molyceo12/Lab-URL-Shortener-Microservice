"""Checks for the custom alias."""

from typing import Any

from django.db.models import Q
from rest_framework import serializers

from shortener.models import ShortURL
from shortener.services.short_codes import CODE_LENGTH
from shortener.utils.messages import ALIAS_TAKEN
from url_shortener.exceptions import Conflict

# Routes that live at the top level, so an alias can't take their place.
RESERVED_ALIASES = {"api", "admin", "health", "metrics"}


def check_alias_format(value: str | None) -> None:
    """Reserved or code-length → 400.

    Generated codes are 7 characters, so a 7-character alias could later clash
    with one.
    """
    if value is None:
        return
    if value.lower() in RESERVED_ALIASES:
        raise serializers.ValidationError("This alias is reserved.")
    if len(value) == CODE_LENGTH:
        raise serializers.ValidationError(
            f"An alias can't be {CODE_LENGTH} characters long."
        )


def check_alias_free(alias: str | None, instance: Any, attrs: dict[str, Any]) -> None:
    """An alias another URL uses → 409; the row being changed doesn't count.

    On create that row is the owner's existing one for this long URL.
    """
    if not alias:
        return
    own = (
        instance
        or ShortURL.objects.filter(
            owner=attrs.get("owner"), original_url=attrs.get("original_url")
        ).first()
    )
    taken = ShortURL.objects.filter(Q(custom_alias=alias) | Q(short_code=alias))
    if own is not None:
        taken = taken.exclude(pk=own.pk)
    if taken.exists():
        raise Conflict(ALIAS_TAKEN)
