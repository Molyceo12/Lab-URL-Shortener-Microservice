"""Input for ``POST /api/v1/account/upgrade/``: move between Free and Premium."""

from typing import Any

from django.db import transaction
from rest_framework import serializers

from accounts.models import User
from accounts.utils.messages import DOWNGRADE_MESSAGE, UPGRADE_MESSAGE


class UpgradeSerializer(serializers.ModelSerializer[User]):
    """The ``plan`` to move to; Premium also needs a ``payment_id`` (not checked)."""

    message = serializers.SerializerMethodField()
    payment_id = serializers.CharField(max_length=100, write_only=True, required=False)
    plan = serializers.ChoiceField(
        choices=[User.Tier.FREE, User.Tier.PREMIUM], write_only=True
    )

    class Meta:
        """The client sends ``plan`` (and ``payment_id``), and gets the new ``tier``."""

        model = User
        fields = ["message", "payment_id", "plan", "tier"]
        read_only_fields = ["tier"]

    def get_message(self, user: User) -> str:
        """Says which way the plan moved."""
        return UPGRADE_MESSAGE if user.tier == User.Tier.PREMIUM else DOWNGRADE_MESSAGE

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        """Paying for Premium needs a payment; going back to Free doesn't."""
        if attrs["plan"] == User.Tier.PREMIUM and not attrs.get("payment_id"):
            raise serializers.ValidationError(
                {"payment_id": ["Needed to upgrade to Premium."]}
            )
        return attrs

    def update(self, instance: User, validated_data: dict[str, Any]) -> User:
        """Free ↔ Premium. Admin's tier isn't changed here; the same plan → 400.

        The user's row is locked while it is checked and saved, so two changes at
        the same moment can't both pass. The database sets ``is_premium``.
        """
        plan = validated_data["plan"]
        with transaction.atomic():
            user = User.objects.select_for_update().get(pk=instance.pk)
            if user.tier == User.Tier.ADMIN:
                raise serializers.ValidationError(
                    {"tier": ["The Admin tier can't change plan here."]}
                )
            if user.tier == plan:
                already = f"You are already on the {user.get_tier_display()} plan."
                raise serializers.ValidationError({"plan": [already]})
            user.tier = plan
            user.save()
        return user
