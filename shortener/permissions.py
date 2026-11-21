"""Who may do what with a short URL."""

from typing import Any

from rest_framework.permissions import BasePermission
from rest_framework.request import Request

from shortener.validations.tier import has_paid_tier


class IsOwner(BasePermission):
    """Only the URL's owner, for reads too: codes can be guessed, details can't."""

    message = "You can only access your own short URLs."

    def has_object_permission(self, request: Request, view: Any, obj: Any) -> bool:
        """The URL belongs to the user who sent the token."""
        return bool(obj.owner == request.user)


class IsPremium(BasePermission):
    """Paid tiers only: Premium and Admin."""

    message = "Analytics are for Premium users."

    def has_permission(self, request: Request, view: Any) -> bool:
        """The user's tier is Premium or Admin."""
        return has_paid_tier(request.user)
