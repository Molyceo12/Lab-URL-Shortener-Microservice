"""Input for ``POST /api/v1/account/upgrade/``."""

from typing import Any

from django.db import transaction
from rest_framework import serializers

from accounts.models import User
from accounts.utils.messages import UPGRADE_MESSAGE
from url_shortener.fields import MessageField


class UpgradeSerializer(serializers.ModelSerializer[User]):
    """A ``payment_id`` (placeholder, not checked) and the ``plan`` to buy."""

    payment_id = serializers.CharField(max_length=100, write_only=True)
    plan = serializers.ChoiceField(choices=[User.Tier.PREMIUM], write_only=True)
    message = MessageField(UPGRADE_MESSAGE)

    class Meta:
        """The client sends ``payment_id`` and ``plan``, and gets the new ``tier``."""

        model = User
        fields = ["message", "payment_id", "plan", "tier"]
        read_only_fields = ["tier"]

    def update(self, instance: User, validated_data: dict[str, Any]) -> User:
        """Only Free users can upgrade; Admin would lose its tier.

        The user's row is locked while it is checked and saved, so two upgrades at
        the same moment can't both pass. The database sets ``is_premium``.
        """
        with transaction.atomic():
            user = User.objects.select_for_update().get(pk=instance.pk)
            if user.tier != User.Tier.FREE:
                raise serializers.ValidationError(
                    {"tier": ["Only Free users can upgrade."]}
                )
            user.tier = validated_data["plan"]
            user.save()
        return user
