"""``/api/v1/analytics/<short_code>/``: detailed clicks for Premium users."""

from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated

from shortener.models import ShortURL
from shortener.permissions import IsOwner, IsPremium
from shortener.serializers import AnalyticsSerializer
from shortener.utils.mixins import CodeOrAliasMixin
from shortener.utils.parameters import CODE_OR_ALIAS
from url_shortener.exceptions import ErrorSerializer


@extend_schema(
    parameters=[CODE_OR_ALIAS],
    responses={
        200: AnalyticsSerializer,
        **dict.fromkeys([401, 403, 404, 500], ErrorSerializer),
    },
)
class AnalyticsView(CodeOrAliasMixin, generics.RetrieveAPIView):  # type: ignore[type-arg]
    """Clicks per day and per country of your URL, by code or alias (Premium only)."""

    permission_classes = [IsAuthenticated, IsPremium, IsOwner]
    serializer_class = AnalyticsSerializer
    queryset = ShortURL.objects.all()
