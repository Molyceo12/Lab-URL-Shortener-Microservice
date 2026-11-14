"""User routes; the project mounts them under ``/api/v1/users/``."""

from django.urls import path

from accounts.views import LoginView, RegisterView

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", LoginView.as_view(), name="login"),
]
