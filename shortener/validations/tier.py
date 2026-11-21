"""Tier rules: paid tiers, active URL limit, and who may use an alias."""

from typing import Any

from rest_framework.exceptions import PermissionDenied

from accounts.models import User
from shortener.models import ShortURL

FREE_ACTIVE_LIMIT = 10


def has_paid_tier(user: Any) -> bool:
    """Premium and Admin get the paid features; anonymous users have no tier."""
    return getattr(user, "tier", None) in {User.Tier.PREMIUM, User.Tier.ADMIN}


def check_active_limit(user: User, instance: Any, details: dict[str, Any]) -> None:
    """Free users: at most 10 active URLs, judged on the result of the change.

    Call it inside the save's transaction: the locked user row stops races.
    """
    if user.tier != User.Tier.FREE:
        return
    counted_now = instance and instance.is_active and not instance.is_expired
    after = ShortURL(
        is_active=details.get("is_active", getattr(instance, "is_active", True)),
        expires_at=details.get("expires_at", getattr(instance, "expires_at", None)),
    )
    if counted_now or not after.is_active or after.is_expired:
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
