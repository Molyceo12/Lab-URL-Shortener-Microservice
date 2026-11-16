"""API routes; the project mounts them under ``/api/v1/``."""

from rest_framework.routers import SimpleRouter

from shortener.views import ShortURLViewSet

router = SimpleRouter()
router.register("urls", ShortURLViewSet, basename="url")

urlpatterns = router.urls
