"""Mixins for account views."""

from accounts.utils.mixins.current_user import CurrentUserUpdateMixin
from accounts.utils.mixins.refresh_cookie import RefreshCookieMixin

__all__ = ["CurrentUserUpdateMixin", "RefreshCookieMixin"]
