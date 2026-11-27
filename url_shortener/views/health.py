"""``GET /health/``: can the app reach its database and Redis?"""

from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

from url_shortener.services.health import health_report


@extend_schema(
    summary="Database and Redis status",
    responses={
        200: OpenApiResponse(description='{"database": "ok", "redis": "ok"}'),
        503: OpenApiResponse(description='The one that failed is "down".'),
    },
)
@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def health(request: Request) -> Response:  # pylint: disable=unused-argument
    """200 when both answer, 503 when one is down (Docker and monitors poll this)."""
    report, healthy = health_report()
    return Response(report, status=200 if healthy else 503)
