"""``POST /api/v1/auth/refresh/``: refresh token → new access token."""

from drf_spectacular.utils import extend_schema
from rest_framework_simplejwt.views import TokenRefreshView

from accounts.serializers import RefreshSerializer
from accounts.utils.mixins import ReadRefreshCookieMixin, SetRefreshCookieMixin
from url_shortener.exceptions import ErrorSerializer


@extend_schema(
    responses={
        200: RefreshSerializer,
        **dict.fromkeys([400, 401, 500], ErrorSerializer),
    }
)
class RefreshView(ReadRefreshCookieMixin, SetRefreshCookieMixin, TokenRefreshView):
    """A ``refresh`` token → a new ``access`` token."""

    serializer_class = RefreshSerializer
