"""``GET /health/``: can the app reach its database and Redis?"""

import logging

from django.db import DatabaseError, connection
from django_redis import get_redis_connection
from drf_spectacular.utils import OpenApiResponse, extend_schema
from redis.exceptions import RedisError
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

from url_shortener.concurrency import run_together

logger = logging.getLogger(__name__)


def check_database() -> bool:
    """True when PostgreSQL answers ``SELECT 1``."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except DatabaseError:
        return False
    return True


def check_redis() -> bool:
    """True when Redis answers ``PING``.

    Asked directly: the cache ignores Redis errors, so it can't tell us.
    """
    try:
        get_redis_connection("default").ping()
    except RedisError:
        return False
    return True


def health_report() -> tuple[dict[str, str], bool]:
    """``{"database": "ok"|"down", "redis": "ok"|"down"}`` and whether all are ok."""
    database, redis = run_together(check_database, check_redis)
    checks = {"database": database, "redis": redis}
    report = {name: "ok" if up else "down" for name, up in checks.items()}
    healthy = all(checks.values())
    if not healthy:
        logger.error("Health check failed", extra=report)
    return report, healthy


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
