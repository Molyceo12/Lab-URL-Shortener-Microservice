"""``/api/v1/users/register/`` and ``/api/v1/users/login/``."""

from drf_spectacular.utils import extend_schema
from rest_framework import generics

from accounts.mixins.check import CheckMixin
from accounts.serializers import LoginSerializer, RegisterSerializer
from accounts.utils.messages import LOGIN_MESSAGES, REGISTER_MESSAGES
from url_shortener.exceptions import ErrorSerializer


@extend_schema(
    responses={
        201: RegisterSerializer,
        400: ErrorSerializer,
        500: ErrorSerializer,
    }
)
class RegisterView(generics.CreateAPIView):  # type: ignore[type-arg]
    """Save a new user with a hashed password."""

    serializer_class = RegisterSerializer
    success_messages = REGISTER_MESSAGES


@extend_schema(
    responses={
        200: LoginSerializer,
        400: ErrorSerializer,
        401: ErrorSerializer,
        500: ErrorSerializer,
    }
)
class LoginView(CheckMixin):
    """Check an email and password; no token, the client keeps the user id."""

    serializer_class = LoginSerializer
    success_messages = LOGIN_MESSAGES
