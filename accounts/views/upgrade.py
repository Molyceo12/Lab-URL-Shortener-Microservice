"""``POST /api/v1/account/upgrade/``: Free → Premium after a payment."""

from drf_spectacular.utils import extend_schema
from rest_framework import generics

from accounts.serializers import UpgradeSerializer
from accounts.utils.messages import UPGRADE_MESSAGES
from accounts.utils.mixins import CurrentUserUpdateMixin
from url_shortener.exceptions import ErrorSerializer


@extend_schema(
    responses={
        200: UpgradeSerializer,
        **dict.fromkeys([400, 401, 500], ErrorSerializer),
    }
)
class UpgradeView(CurrentUserUpdateMixin, generics.UpdateAPIView):  # type: ignore[type-arg]
    """Upgrade the logged-in Free user to Premium with a ``payment_id``."""

    serializer_class = UpgradeSerializer
    success_messages = UPGRADE_MESSAGES
    http_method_names = ["post"]
