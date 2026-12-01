"""API routes; the project mounts them under ``/api/v1/``."""

from django.urls import path
from rest_framework.routers import SimpleRouter

from shortener.views import AnalyticsView, ShortURLViewSet

router = SimpleRouter()
router.register("urls", ShortURLViewSet, basename="url")

urlpatterns = [
    path("analytics/<str:short_code>/", AnalyticsView.as_view(), name="url-analytics"),
    *router.urls,
]
