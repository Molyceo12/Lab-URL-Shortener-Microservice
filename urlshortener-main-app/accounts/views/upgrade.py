"""``POST /api/v1/account/upgrade/``: Free → Premium (with a payment) or back."""

from drf_spectacular.utils import extend_schema
from rest_framework import generics

from accounts.serializers import UpgradeSerializer
from accounts.utils.mixins import CurrentUserUpdateMixin
from url_shortener.exceptions import ErrorSerializer
from url_shortener.utils.throttles import ScopedMinutesThrottle


@extend_schema(
    responses={
        200: UpgradeSerializer,
        **dict.fromkeys([400, 401, 500], ErrorSerializer),
    }
)
class UpgradeView(CurrentUserUpdateMixin, generics.UpdateAPIView):  # type: ignore[type-arg]
    """Move the logged-in user to the ``plan`` sent: Premium or Free."""

    serializer_class = UpgradeSerializer
    http_method_names = ["post"]
    throttle_scope = "upgrade"
    throttle_classes = [ScopedMinutesThrottle]
