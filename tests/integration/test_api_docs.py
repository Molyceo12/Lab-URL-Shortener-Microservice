"""Tests for the OpenAPI schema and the Swagger UI."""

from typing import Any

import pytest
from django.test import Client


@pytest.fixture(name="paths")
def fixture_paths(client: Client) -> dict[str, Any]:
    """The ``paths`` part of the OpenAPI schema."""
    response = client.get("/api/schema/", {"format": "json"})
    assert response.status_code == 200
    paths: dict[str, Any] = response.json()["paths"]
    return paths


CHANGE = {"200", "400", "401", "403", "404", "409", "500"}


@pytest.mark.parametrize(
    ("path", "method", "codes"),
    [
        ("/api/v1/urls/", "get", {"200", "400", "401", "500"}),
        ("/api/v1/urls/", "post", {"200", "201", "400", "401", "403", "409", "500"}),
        (
            "/api/v1/urls/{short_code}/",
            "get",
            {"200", "400", "401", "403", "404", "500"},
        ),
        ("/api/v1/urls/{short_code}/", "put", {*CHANGE}),
        ("/api/v1/urls/{short_code}/", "patch", {*CHANGE}),
        ("/api/v1/urls/{short_code}/", "delete", {"204", "401", "403", "404"}),
        ("/{short_code}/", "get", {"302", "404", "410", "500"}),
        ("/api/v1/auth/register/", "post", {"201", "400", "429", "500", "503"}),
        ("/api/v1/auth/login/", "post", {"200", "400", "401", "429", "500", "503"}),
        ("/api/v1/auth/refresh/", "post", {"200", "400", "401", "500"}),
        ("/api/v1/account/upgrade/", "post", {"200", "400", "401", "500"}),
        ("/api/v1/analytics/{short_code}/", "get", {"200", "401", "403", "404", "500"}),
    ],
)
def test_schema_lists_every_endpoint_with_its_codes(
    paths: dict[str, Any], path: str, method: str, codes: set[str]
) -> None:
    """Swagger documents each endpoint and its success and error codes."""
    assert set(paths[path][method]["responses"]) == codes


@pytest.mark.parametrize("path", ["/api/v1/auth/refresh/", "/api/v1/auth/logout/"])
def test_cookie_endpoints_ask_for_no_body(paths: dict[str, Any], path: str) -> None:
    """The refresh token comes from its cookie, so Swagger shows no body."""
    assert "requestBody" not in paths[path]["post"]


def test_list_documents_its_filters(paths: dict[str, Any]) -> None:
    """``?status=`` and ``?ordering=`` show up in Swagger."""
    names = {param["name"] for param in paths["/api/v1/urls/"]["get"]["parameters"]}
    assert {"status", "ordering", "page"} <= names
