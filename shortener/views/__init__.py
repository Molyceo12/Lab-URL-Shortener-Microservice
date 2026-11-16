"""API and redirect views for short URLs."""

from shortener.views.redirect import redirect_to_original
from shortener.views.short_url import ShortURLViewSet

__all__ = ["ShortURLViewSet", "redirect_to_original"]
