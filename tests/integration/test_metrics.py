"""``GET /metrics``: Prometheus numbers behind a bearer token."""

from typing import Any

import pytest
from django.test import Client


@pytest.mark.parametrize(
    ("token", "header", "status"),
    [
        ("s3cret", "Bearer s3cret", 200),
        ("s3cret", "Bearer wrong", 403),
        ("s3cret", "", 403),
        ("", "Bearer ", 403),
    ],
)
def test_metrics_need_the_token(
    client: Client, settings: Any, token: str, header: str, status: int
) -> None:
    """Right token → the numbers; wrong, missing, or no token set → 403."""
    settings.METRICS_TOKEN = token
    response = client.get("/metrics", HTTP_AUTHORIZATION=header)
    assert response.status_code == status
    if status == 200:
        assert b"django_http_requests_total_by_method_total" in response.content
