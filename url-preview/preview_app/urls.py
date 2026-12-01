"""Routes of the preview app."""

from django.urls import path

from . import views

urlpatterns = [
    path("", views.preview, name="preview"),
]
