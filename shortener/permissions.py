"""Who may do what with a short URL."""

from typing import Any

from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.request import Request

from shortener.validations.tier import has_paid_tier


class IsOwnerOrReadOnly(BasePermission):
    """Anyone logged in can read a URL; only its owner can change or delete it."""

    message = "You can only change your own short URLs."

    def has_object_permission(self, request: Request, view: Any, obj: Any) -> bool:
        """GET / HEAD / OPTIONS pass; PUT / PATCH / DELETE need the owner."""
        return request.method in SAFE_METHODS or obj.owner == request.user


class IsOwner(BasePermission):
    """Only the URL's owner, for reads too (analytics)."""

    message = "You can only see analytics of your own short URLs."

    def has_object_permission(self, request: Request, view: Any, obj: Any) -> bool:
        """The URL belongs to the user who sent the token."""
        return bool(obj.owner == request.user)


class IsPremium(BasePermission):
    """Paid tiers only: Premium and Admin."""

    message = "Analytics are for Premium users."

    def has_permission(self, request: Request, view: Any) -> bool:
        """The user's tier is Premium or Admin."""
        return has_paid_tier(request.user)
