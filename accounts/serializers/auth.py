"""Register a user and check a login, both with email and password."""

from typing import Any

from django.contrib.auth import authenticate
from rest_framework import serializers

from accounts.models import User
from url_shortener.exceptions import WrongLogin


class RegisterSerializer(serializers.ModelSerializer[User]):
    """Takes ``email`` and ``password``; returns ``id`` and ``email``."""

    password = serializers.CharField(write_only=True)

    class Meta:
        """The password goes in, never out."""

        model = User
        fields = ["id", "email", "password"]

    def create(self, validated_data: dict[str, Any]) -> User:
        """``create_user`` stores the password hashed."""
        email = validated_data["email"]
        return User.objects.create_user(
            username=email, email=email, password=validated_data["password"]
        )


class LoginSerializer(serializers.Serializer[User]):  # pylint: disable=abstract-method
    """Takes ``email`` and ``password``; ``data`` is the user's ``id`` and ``email``."""

    id = serializers.IntegerField(read_only=True)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs: dict[str, Any]) -> Any:
        """The matching user; a wrong email or password → 401."""
        user = authenticate(email=attrs["email"].lower(), password=attrs["password"])
        if user is None:
            raise WrongLogin()
        return user
