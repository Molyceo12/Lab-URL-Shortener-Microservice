"""``POST /api/v1/auth/login/``: email + password → tokens."""

from drf_spectacular.utils import extend_schema
from rest_framework_simplejwt.views import TokenObtainPairView

from accounts.serializers import LoginSerializer
from accounts.utils.mixins import CountFailedLoginsMixin, SetTokenCookiesMixin
from url_shortener.exceptions import ErrorSerializer
from url_shortener.utils.throttles import LoginEmailThrottle, ScopedMinutesThrottle


@extend_schema(
    responses={
        200: LoginSerializer,
        **dict.fromkeys([400, 401, 429, 500, 503], ErrorSerializer),
    }
)
class LoginView(CountFailedLoginsMixin, SetTokenCookiesMixin, TokenObtainPairView):
    """Email + password → ``access`` (5 min) and ``refresh`` (1 day) cookies.

    5 tries per minute per IP, 5 wrong passwords per 10 minutes per email → ``429``.
    Redis down → ``503``.
    """

    serializer_class = LoginSerializer
    throttle_scope = "login"
    throttle_classes = [ScopedMinutesThrottle, LoginEmailThrottle]
