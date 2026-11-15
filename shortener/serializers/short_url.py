"""Validate short URL input and show saved short URLs."""

import ipaddress
from datetime import datetime
from typing import Any
from urllib.parse import urlsplit

from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers

from shortener.models import ShortURL
from shortener.serializers.fields import TagNamesField
from shortener.services.limits import check_active_limit, check_alias_allowed
from shortener.services.short_codes import CODE_LENGTH, create_short_url, set_tags
from url_shortener.exceptions import Conflict

# Routes that live at the top level, so an alias can't take their place.
RESERVED_ALIASES = {"api", "admin"}


class ShortURLSerializer(serializers.ModelSerializer[ShortURL]):
    """Takes the URL and its details; returns them with the code and link."""

    short_url = serializers.SerializerMethodField()
    custom_alias = serializers.RegexField(
        r"^[A-Za-z0-9-]+$", max_length=50, required=False, allow_null=True
    )
    tags = TagNamesField(required=False)
    # The logged-in user; the client never sends it.
    owner: serializers.PrimaryKeyRelatedField[Any] = serializers.PrimaryKeyRelatedField(
        read_only=True
    )

    class Meta:
        """The client sends only what it may change."""

        model = ShortURL
        fields = [
            "original_url",
            "short_code",
            "short_url",
            "custom_alias",
            "title",
            "description",
            "expires_at",
            "is_active",
            "tags",
            "owner",
            "click_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["short_code", "click_count", "created_at", "updated_at"]
        # Without a default, a form post with no is_active box would mean False.
        extra_kwargs = {"is_active": {"default": True}}
        # DRF would turn the owner + URL constraint into a check that refuses a
        # known URL; the service returns that row instead.
        validators: list[Any] = []

    def get_short_url(self, obj: ShortURL) -> str:
        """Full link to open, e.g. ``http://localhost:8000/aB3xY9z/``."""
        path = f"/{obj.short_code}/"
        request: Any = self.context.get("request")
        return str(request.build_absolute_uri(path)) if request else path

    def validate_original_url(self, value: str) -> str:
        """Only public web links: http or https, not a local or private address,
        and not one of our own short links (that would redirect in a loop)."""
        parts = urlsplit(value)
        if parts.scheme.lower() not in {"http", "https"}:
            raise serializers.ValidationError("Only http and https links are allowed.")
        host = (parts.hostname or "").lower()
        if host == "localhost" or host.endswith(".localhost") or _is_private_ip(host):
            raise serializers.ValidationError("Local or private addresses are refused.")
        request: Any = self.context.get("request")
        if request is not None and host == request.get_host().split(":")[0].lower():
            raise serializers.ValidationError("This is already a short link.")
        return value

    def validate_custom_alias(self, value: str | None) -> str | None:
        """Reserved or code-length → 400.

        Generated codes are 7 characters, so a 7-character alias could later
        clash with one.
        """
        if value is None:
            return value
        if value.lower() in RESERVED_ALIASES:
            raise serializers.ValidationError("This alias is reserved.")
        if len(value) == CODE_LENGTH:
            raise serializers.ValidationError(
                f"An alias can't be {CODE_LENGTH} characters long."
            )
        return value

    def validate_expires_at(self, value: datetime | None) -> datetime | None:
        """An expiry must be in the future."""
        if value is not None and value <= timezone.now():
            raise serializers.ValidationError("Must be in the future.")
        return value

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        """Tier rules (alias, active limit); alias used by another URL → 409; so is
        a long URL the owner has."""
        user = self.context["request"].user
        alias = attrs.get("custom_alias")
        if alias and alias != getattr(self.instance, "custom_alias", None):
            check_alias_allowed(user)
        was_active = self.instance.is_active if self.instance else False
        if attrs.get("is_active") and not was_active:
            check_active_limit(user)
        if alias:
            # On create, the owner's row for this long URL is the one changing.
            own = (
                self.instance
                or ShortURL.objects.filter(
                    owner=user, original_url=attrs.get("original_url")
                ).first()
            )
            taken = ShortURL.objects.filter(Q(custom_alias=alias) | Q(short_code=alias))
            if own is not None:
                taken = taken.exclude(pk=own.pk)
            if taken.exists():
                raise Conflict("This alias is already taken.")
        url = attrs.get("original_url")
        if self.instance is not None and url is not None:
            same = ShortURL.objects.filter(
                owner=self.instance.owner, original_url=url
            ).exclude(pk=self.instance.pk)
            if same.exists():
                raise Conflict("You already have a short URL for this long URL.")
        return attrs

    def create(self, validated_data: dict[str, Any]) -> ShortURL:
        """New code for a new long URL; the owner's row for a known one."""
        return create_short_url(owner=self.context["request"].user, **validated_data)

    def update(self, instance: ShortURL, validated_data: dict[str, Any]) -> ShortURL:
        """Save the fields, then the tags (names, not ``Tag`` objects)."""
        tags = validated_data.pop("tags", None)
        instance = super().update(instance, validated_data)
        if tags is not None:
            set_tags(instance, tags)
        return instance


def _is_private_ip(host: str) -> bool:
    """True for an IP address that isn't on the public internet (127.0.0.1, 10.x)."""
    try:
        return not ipaddress.ip_address(host).is_global
    except ValueError:
        return False
