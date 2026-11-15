"""Root URL routes of the project."""

from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from accounts.views import UpgradeView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
    path("api/v1/auth/", include("accounts.urls")),
    path("api/v1/account/upgrade/", UpgradeView.as_view(), name="upgrade"),
    path("api/v1/", include("shortener.urls.api")),
    # Last: catch-all short code route, not versioned.
    path("", include("shortener.urls.redirect")),
]
