"""The ``Click`` model: one visit to a short URL."""

from django.db import models


class Click(models.Model):
    """A single redirect of a short URL, with where it came from."""

    url = models.ForeignKey(
        "shortener.ShortURL", on_delete=models.CASCADE, related_name="clicks"
    )
    # BRIN-indexed on PostgreSQL only (migration 0011); SQLite has no BRIN.
    clicked_at = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    city = models.CharField(max_length=100, null=True, blank=True)  # noqa: DJ001
    country = models.CharField(max_length=100, null=True, blank=True)  # noqa: DJ001
    user_agent = models.TextField(blank=True)
    referrer = models.URLField(max_length=2048, null=True, blank=True)  # noqa: DJ001
    # Set by the redirect; a re-run task (worker crashed before the ack) is skipped.
    click_id = models.UUIDField(null=True, blank=True, editable=False)

    objects = models.Manager()

    class Meta:
        """Newest clicks first; one ``click_id`` per URL."""

        ordering = ["-clicked_at"]
        # Per URL, not global: a random clash on another URL is still saved.
        constraints = [
            models.UniqueConstraint(
                fields=["url", "click_id"], name="unique_click_id_per_url"
            )
        ]

    def __str__(self) -> str:
        """Show which URL was clicked and when."""
        return f"{self.url_id} at {self.clicked_at}"
