"""``GET /metrics``: Prometheus numbers, only for the holder of ``METRICS_TOKEN``."""

from django.conf import settings
from django.http import HttpRequest, HttpResponse, HttpResponseForbidden
from django.utils.crypto import constant_time_compare
from django_prometheus.exports import ExportToDjangoView


def metrics(request: HttpRequest) -> HttpResponse:
    """The port is public, so a bearer token keeps the numbers private."""
    token = settings.METRICS_TOKEN
    sent = request.headers.get("Authorization", "")
    if not token or not constant_time_compare(sent, f"Bearer {token}"):
        return HttpResponseForbidden()
    response: HttpResponse = ExportToDjangoView(request)
    return response
