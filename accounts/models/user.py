"""The ``User`` model: Django's user, logged in by email, with a tier."""

from typing import Any

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.functions import Lower


class User(AbstractUser):
    """Logs in with email; ``tier`` sets the URL limits."""

    class Tier(models.TextChoices):  # pylint: disable=too-many-ancestors
        """Business tier only. Admin rights come from ``is_staff``."""

        FREE = "free", "Free"
        PREMIUM = "premium", "Premium"
        ADMIN = "admin", "Admin"

    email = models.EmailField(unique=True)
    # The database works it out from tier, so a bulk update can't leave it wrong.
    is_premium = models.GeneratedField(
        expression=models.Q(tier="premium"),  # type: ignore[arg-type]
        output_field=models.BooleanField(),
        db_persist=True,
    )
    tier = models.CharField(max_length=10, choices=Tier.choices, default=Tier.FREE)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    class Meta(AbstractUser.Meta):  # type: ignore[name-defined,misc]
        """``Bob@x.com`` and ``bob@x.com`` are one account, even without ``save()``."""

        constraints = [
            models.UniqueConstraint(Lower("email"), name="user_email_unique_any_case")
        ]

    def save(self, *args: Any, **kwargs: Any) -> None:
        """Lowercase the email (the constraint only refuses case duplicates)."""
        self.email = self.email.lower()
        super().save(*args, **kwargs)
