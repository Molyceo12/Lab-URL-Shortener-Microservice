"""Input for ``POST /api/v1/auth/register/``."""

from typing import Any

from rest_framework import serializers
from rest_framework.validators import UniqueValidator

from accounts.models import User
from accounts.services.register import register_user
from accounts.utils.messages import EMAIL_TAKEN, REGISTER_MESSAGE
from accounts.validations.password import check_password_rules
from url_shortener.utils.fields import MessageField


class RegisterSerializer(serializers.ModelSerializer[User]):
    """A new account: email, username and a strong password.

    ``tier`` is only shown: every new user starts as ``free``.
    """

    # iexact: Bob@x.com and bob@x.com are the same account (emails are saved lowercase).
    email = serializers.EmailField(
        validators=[
            UniqueValidator(
                queryset=User.objects.all(),
                lookup="iexact",
                message=EMAIL_TAKEN,
            )
        ]
    )
    password = serializers.CharField(write_only=True, style={"input_type": "password"})
    message = MessageField(REGISTER_MESSAGE)

    class Meta:
        """The client sends email, username and password."""

        model = User
        fields = ["message", "email", "username", "password", "tier"]
        read_only_fields = ["tier"]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        """Password rules (see ``validations/password.py``)."""
        check_password_rules(attrs)
        return attrs

    def create(self, validated_data: dict[str, Any]) -> User:
        """Create the account (see ``services/register.py``)."""
        return register_user(**validated_data)
