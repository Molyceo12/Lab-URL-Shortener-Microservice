"""``POST /api/v1/auth/refresh/``: refresh token → new access token."""

from drf_spectacular.utils import extend_schema
from rest_framework_simplejwt.views import TokenRefreshView

from accounts.serializers import RefreshSerializer
from accounts.utils.mixins import ReadRefreshCookieMixin, SetTokenCookiesMixin
from url_shortener.exceptions import ErrorSerializer
from url_shortener.utils.throttles import ScopedMinutesThrottle


@extend_schema(
    # No body: the refresh token comes from its cookie.
    request=None,
    responses={
        200: RefreshSerializer,
        **dict.fromkeys([400, 401, 500], ErrorSerializer),
    },
)
class RefreshView(ReadRefreshCookieMixin, SetTokenCookiesMixin, TokenRefreshView):
    """A ``refresh`` token → new ``access`` and ``refresh`` cookies."""

    serializer_class = RefreshSerializer
    throttle_scope = "refresh"
    throttle_classes = [ScopedMinutesThrottle]
