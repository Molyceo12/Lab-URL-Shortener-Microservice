"""``POST /api/v1/auth/logout/``: both tokens stop working."""

from typing import Any

from drf_spectacular.utils import extend_schema
from rest_framework.permissions import IsAuthenticated
from rest_framework.settings import api_settings
from rest_framework_simplejwt.views import TokenViewBase

from accounts.serializers import LogoutSerializer
from accounts.utils.mixins import DeleteTokenCookiesMixin, ReadRefreshCookieMixin
from url_shortener.exceptions import ErrorSerializer
from url_shortener.utils.throttles import ScopedMinutesThrottle

# simplejwt's token views need no login; logout needs the access token.
AUTHENTICATION = api_settings.DEFAULT_AUTHENTICATION_CLASSES


@extend_schema(
    # No body: the refresh token comes from its cookie.
    request=None,
    responses={
        200: LogoutSerializer,
        **dict.fromkeys([400, 401, 500, 503], ErrorSerializer),
    },
)
class LogoutView(ReadRefreshCookieMixin, DeleteTokenCookiesMixin, TokenViewBase):
    """Access token in the header or cookie; both cookies are deleted after."""

    permission_classes: Any = [IsAuthenticated]
    authentication_classes: Any = AUTHENTICATION
    serializer_class = LogoutSerializer
    throttle_scope = "logout"
    throttle_classes = [ScopedMinutesThrottle]
