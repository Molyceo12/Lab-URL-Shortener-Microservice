"""Routes: admin, the versioned preview endpoint and its Swagger docs."""

from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/preview/", include("preview_app.urls")),
    # Under the same prefix, so the gateway routes all of it with one rule.
    path("api/v1/preview/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/v1/preview/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="docs",
    ),
]
