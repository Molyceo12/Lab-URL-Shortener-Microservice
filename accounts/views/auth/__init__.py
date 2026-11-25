"""``/api/v1/auth/``: register, log in, log out, refresh the access token."""

from accounts.views.auth.login import LoginView
from accounts.views.auth.logout import LogoutView
from accounts.views.auth.refresh import RefreshView
from accounts.views.auth.register import RegisterView

__all__ = ["LoginView", "LogoutView", "RefreshView", "RegisterView"]
