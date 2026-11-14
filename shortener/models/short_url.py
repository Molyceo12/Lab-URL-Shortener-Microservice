"""The ``ShortURL`` model: one long URL and its short code."""

from typing import Any

from django.conf import settings
from django.db import models
from django.db.models import Count
from django.utils import timezone

from shortener.models.managers import ShortURLQuerySet
from shortener.models.tag import Tag

SHORT_CODE_MAX_LENGTH = 10


class ShortURL(models.Model):
    """A long URL saved under a unique short code."""

    original_url = models.URLField(max_length=2048)
    # unique=True also gives the column an index, so lookups by code are fast.
    # NULL only between the insert and the ID code that follows it.
    short_code = models.CharField(  # noqa: DJ001
        max_length=SHORT_CODE_MAX_LENGTH, unique=True, null=True
    )
    # null=True: many URLs have no alias, and unique allows many NULLs.
    custom_alias = models.CharField(max_length=50, unique=True, null=True, blank=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="short_urls",
    )
    is_active = models.BooleanField(default=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    # The brief asks for nullable CharFields (Django's default would be "").
    title = models.CharField(max_length=200, null=True, blank=True)  # noqa: DJ001
    description = models.CharField(max_length=500, null=True, blank=True)  # noqa: DJ001
    favicon = models.CharField(max_length=2048, null=True, blank=True)  # noqa: DJ001
    click_count = models.PositiveIntegerField(default=0)
    tags = models.ManyToManyField(Tag, blank=True, related_name="short_urls")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ShortURLQuerySet.as_manager()

    class Meta:
        """Newest short URLs first."""

        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["created_at"]),
            models.Index(fields=["expires_at"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(expires_at__isnull=True)
                | models.Q(expires_at__gt=models.F("created_at")),
                name="expires_after_created",
            ),
            # One short URL per owner per long URL. NULLs never clash, so rows
            # without an owner need the second, partial rule.
            models.UniqueConstraint(
                fields=["owner", "original_url"],
                name="one_short_url_per_owner_and_url",
            ),
            models.UniqueConstraint(
                fields=["original_url"],
                condition=models.Q(owner__isnull=True),
                name="one_short_url_per_url_without_owner",
            ),
        ]

    def __str__(self) -> str:
        """Show the code and where it points."""
        return f"{self.short_code} -> {self.original_url}"

    @property
    def is_expired(self) -> bool:
        """True once ``expires_at`` has passed."""
        return self.expires_at is not None and self.expires_at <= timezone.now()

    def clicks_by_country(self) -> list[dict[str, Any]]:
        """Clicks per country, most first, counted in SQL (one ``GROUP BY`` query)."""
        totals = self.clicks.values("country").annotate(total=Count("id"))
        return list(totals.order_by("-total", "country"))
