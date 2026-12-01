"""Checks for moving between Free and Premium."""

from typing import Any

from rest_framework import serializers

from accounts.models import User


def check_payment(attrs: dict[str, Any]) -> None:
    """Paying for Premium needs a ``payment_id``; going back to Free doesn't."""
    if attrs["plan"] == User.Tier.PREMIUM and not attrs.get("payment_id"):
        raise serializers.ValidationError(
            {"payment_id": ["Needed to upgrade to Premium."]}
        )


def check_plan_change(user: User, plan: str) -> None:
    """Admin's tier isn't changed here; moving to the plan you have → 400."""
    if user.tier == User.Tier.ADMIN:
        raise serializers.ValidationError(
            {"tier": ["The Admin tier can't change plan here."]}
        )
    if user.tier == plan:
        already = f"You are already on the {user.get_tier_display()} plan."
        raise serializers.ValidationError({"plan": [already]})
