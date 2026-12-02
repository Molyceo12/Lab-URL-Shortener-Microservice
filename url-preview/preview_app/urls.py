"""Routes of the preview app."""

from django.urls import path

from preview_app.views.preview import preview

urlpatterns = [
    path("", preview, name="preview"),
]
