"""``POST /api/v1/auth/logout/``: both tokens stop working."""

from drf_spectacular.utils import extend_schema
from rest_framework.permissions import IsAuthenticated
from rest_framework.settings import api_settings
from rest_framework_simplejwt.views import TokenViewBase

from accounts.serializers import LogoutSerializer
from url_shortener.exceptions import ErrorSerializer

# simplejwt's token views need no login; logout needs the access token.
AUTHENTICATION = api_settings.DEFAULT_AUTHENTICATION_CLASSES


@extend_schema(
    responses={
        200: LogoutSerializer,
        **dict.fromkeys([400, 401, 500, 503], ErrorSerializer),
    }
)
class LogoutView(TokenViewBase):
    """Send your ``refresh`` token with your access token in the header."""

    permission_classes = [IsAuthenticated]  # type: ignore[assignment]
    authentication_classes = AUTHENTICATION  # type: ignore[assignment]
    serializer_class = LogoutSerializer
