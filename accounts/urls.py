"""Account routes; the project mounts them under ``/api/v1/``."""

from django.urls import path

from accounts.views import LoginView, RefreshView, RegisterView, UpgradeView

urlpatterns = [
    path("auth/register/", RegisterView.as_view(), name="register"),
    path("auth/login/", LoginView.as_view(), name="login"),
    path("auth/refresh/", RefreshView.as_view(), name="refresh"),
    path("account/upgrade/", UpgradeView.as_view(), name="upgrade"),
]
