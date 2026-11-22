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
    # NULL only between the insert and its ID-based code; unique also indexes it.
    short_code = models.CharField(  # noqa: DJ001
        max_length=SHORT_CODE_MAX_LENGTH, unique=True, null=True
    )
    # null=True: many URLs have no alias, and unique allows many NULLs.
    custom_alias = models.CharField(max_length=50, unique=True, null=True, blank=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="short_urls"
    )
    is_active = models.BooleanField(default=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    # The brief asks for nullable CharFields (Django's default would be "").
    title = models.CharField(max_length=200, null=True, blank=True)  # noqa: DJ001
    description = models.CharField(max_length=500, null=True, blank=True)  # noqa: DJ001
    favicon = models.CharField(max_length=2048, null=True, blank=True)  # noqa: DJ001
    click_count = models.PositiveIntegerField(default=0)
    # Not a column: create_short_url sets it when the owner already had the URL.
    resubmitted = False
    # Not columns: set before a save, so only redirect changes clear the cache,
    # and a renamed alias's old key is cleared too.
    old_alias: str | None = None
    redirect_changed = False
    tags = models.ManyToManyField(Tag, blank=True, related_name="short_urls")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ShortURLQuerySet.as_manager()

    class Meta:
        """Newest short URLs first."""

        ordering = ["-created_at"]
        indexes = [
            # The list: one owner's URLs, newest first.
            models.Index(fields=["owner", "-created_at"], name="url_owner_newest"),
            # The Free limit counts one owner's active URLs; inactive rows stay out.
            models.Index(
                fields=["owner"],
                condition=models.Q(is_active=True),
                name="url_owner_active",
            ),
            # B-tree, not BRIN: expiry dates don't grow in row order.
            models.Index(fields=["expires_at"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(expires_at__isnull=True)
                | models.Q(expires_at__gt=models.F("created_at")),
                name="expires_after_created",
            ),
            # One short URL per owner per long URL.
            models.UniqueConstraint(
                fields=["owner", "original_url"],
                name="one_short_url_per_owner_and_url",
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
