"""Validate short URL input and show saved short URLs."""

from datetime import datetime
from typing import Any

from django.db import IntegrityError, transaction
from rest_framework import serializers

from shortener.models import ShortURL
from shortener.serializers.fields import TagNamesField
from shortener.services.short_codes import create_short_url, set_tags
from shortener.utils.messages import ALIAS_TAKEN, SHORT_URL_MESSAGES
from shortener.validations.alias import check_alias_format, check_alias_free
from shortener.validations.expiry import check_future
from shortener.validations.tier import check_active_limit, check_alias_allowed
from shortener.validations.url import check_not_duplicate, check_public_url
from url_shortener.exceptions import Conflict


class ShortURLSerializer(serializers.ModelSerializer[ShortURL]):
    """Takes the URL and its details; returns them with the code and link."""

    message = serializers.SerializerMethodField()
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
            "message",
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

        validators: list[Any] = []

    def get_fields(self) -> dict[str, Any]:
        """A list item has no message: the page has one (``ShortURLPagination``)."""
        fields: dict[str, Any] = super().get_fields()
        if getattr(self.context.get("view"), "action", None) == "list":
            fields.pop("message")
        return fields

    def get_message(self, obj: ShortURL) -> str:
        """The text for the view's action; a resubmitted URL says it was updated."""
        action = getattr(self.context.get("view"), "action", None)
        return SHORT_URL_MESSAGES.get(
            "resubmitted" if obj.resubmitted else str(action), ""
        )

    def get_short_url(self, obj: ShortURL) -> str:
        """Full link to open, e.g. ``http://localhost:8000/aB3xY9z/``."""
        path = f"/{obj.short_code}/"
        request: Any = self.context.get("request")
        return str(request.build_absolute_uri(path)) if request else path

    def validate_original_url(self, value: str) -> str:
        """Only public web links (see ``validations/url.py``)."""
        check_public_url(value, self.context.get("request"))
        return value

    def validate_custom_alias(self, value: str | None) -> str | None:
        """Not reserved, not code-length (see ``validations/alias.py``)."""
        check_alias_format(value)
        return value

    def validate_expires_at(self, value: datetime | None) -> datetime | None:
        """In the future."""
        check_future(value)
        return value

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        """Alias tier rule; alias used by another URL → 409; so is a long URL the
        owner has. The active limit runs at save time, under a lock."""
        user = self.context["request"].user
        alias = attrs.get("custom_alias")
        check_alias_allowed(user, self.instance, alias)
        check_alias_free(alias, self.instance, {**attrs, "owner": user})
        check_not_duplicate(self.instance, attrs.get("original_url"))
        return attrs

    def create(self, validated_data: dict[str, Any]) -> ShortURL:
        """New code for a new long URL; the owner's row for a known one."""
        return create_short_url(owner=self.context["request"].user, **validated_data)

    def update(self, instance: ShortURL, validated_data: dict[str, Any]) -> ShortURL:
        """Save the fields, then the tags (names, not ``Tag`` objects)."""
        tags = validated_data.pop("tags", None)
        try:
            with transaction.atomic():
                check_active_limit(
                    self.context["request"].user,
                    instance,
                    validated_data.get("is_active"),
                )
                instance = super().update(instance, validated_data)
        except IntegrityError:
            # Another request took the alias (or long URL) after validate() ran.
            check_not_duplicate(instance, validated_data.get("original_url"))
            raise Conflict(ALIAS_TAKEN) from None
        if tags is not None:
            set_tags(instance, tags)
        return instance
