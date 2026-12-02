"""Routes: admin, the preview endpoint and its Swagger docs."""

from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("preview/", include("preview_app.urls")),
    # Under /preview/ so the gateway can route them: the main app owns /api/docs/.
    path("preview/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "preview/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"
    ),
]
