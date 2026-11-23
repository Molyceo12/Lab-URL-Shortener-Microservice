"""Can the app reach its database and Redis?"""

import logging

from django.db import DatabaseError, connection
from django_redis import get_redis_connection
from redis.exceptions import RedisError

from url_shortener.utils.concurrency import run_together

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
