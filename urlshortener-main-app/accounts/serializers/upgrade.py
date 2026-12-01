"""Input for ``POST /api/v1/account/upgrade/``: move between Free and Premium."""

from typing import Any

from rest_framework import serializers

from accounts.models import User
from accounts.services.plan import change_plan
from accounts.utils.messages import DOWNGRADE_MESSAGE, UPGRADE_MESSAGE
from accounts.validations.plan import check_payment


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
        """Premium needs a payment (see ``validations/plan.py``)."""
        check_payment(attrs)
        return attrs

    def update(self, instance: User, validated_data: dict[str, Any]) -> User:
        """Move to the plan (see ``services/plan.py``)."""
        return change_plan(instance, validated_data["plan"])
