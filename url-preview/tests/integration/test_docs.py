"""Tests for the OpenAPI schema and the Swagger UI."""

from typing import Any

import pytest
from rest_framework.test import APIClient


@pytest.fixture(name="client")
def fixture_client() -> APIClient:
    """An API client for the docs pages."""
    return APIClient()


def test_schema_documents_preview_and_its_codes(client: APIClient) -> None:
    """``POST /api/v1/preview/`` is in the schema with its success and error codes."""
    response = client.get("/api/v1/preview/schema/", {"format": "json"})
    assert response.status_code == 200
    paths: dict[str, Any] = response.json()["paths"]
    assert set(paths["/api/v1/preview/"]["post"]["responses"]) == {
        "200",
        "400",
        "403",
        "415",
        "502",
        "503",
    }


def test_swagger_page_loads(client: APIClient) -> None:
    """The Swagger UI page is served."""
    assert client.get("/api/v1/preview/docs/").status_code == 200
