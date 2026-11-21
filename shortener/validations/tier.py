"""Tier rules: paid tiers, active URL limit, and who may use an alias."""

from datetime import datetime
from typing import Any

from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from accounts.models import User
from shortener.models import ShortURL

FREE_ACTIVE_LIMIT = 10


def has_paid_tier(user: Any) -> bool:
    """Premium and Admin get the paid features; anonymous users have no tier."""
    return getattr(user, "tier", None) in {User.Tier.PREMIUM, User.Tier.ADMIN}


def _counts_as_active(is_active: bool, expires_at: datetime | None) -> bool:
    """Switched on and not expired."""
    return is_active and (expires_at is None or expires_at > timezone.now())


def check_active_limit(user: User, instance: Any, details: dict[str, Any]) -> None:
    """Free users: at most 10 active URLs, judged on the result of the change.

    Call it inside the save's transaction: the locked user row stops races.
    """
    counted_now = instance is not None and _counts_as_active(
        instance.is_active, instance.expires_at
    )
    counted_after = _counts_as_active(
        details.get("is_active", instance.is_active if instance else True),
        details.get("expires_at", instance.expires_at if instance else None),
    )
    if counted_now or not counted_after or user.tier != User.Tier.FREE:
        return
    User.objects.select_for_update().filter(pk=user.pk).first()
    active = ShortURL.objects.filter(owner=user).active_urls().count()
    if active >= FREE_ACTIVE_LIMIT:
        raise PermissionDenied(f"Free plan: at most {FREE_ACTIVE_LIMIT} active URLs.")


def check_alias_allowed(user: User, instance: Any, alias: str | None) -> None:
    """Custom aliases are a paid feature; keeping the current one is fine."""
    if not alias or alias == getattr(instance, "custom_alias", None):
        return
    if user.tier == User.Tier.FREE:
        raise PermissionDenied("Custom aliases are for Premium users.")
