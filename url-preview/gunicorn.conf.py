"""Gunicorn reads this on start: registers the container in Consul."""

from typing import Any

from short_url_preview.network.consul import register

SERVICE = "preview"
# Traefik builds the routes from these tags (read through Consul): the API only on
# the internal entrypoint (:8080, never published), the docs on the public one.
TAGS = [
    "traefik.enable=true",
    "traefik.http.routers.preview-api.rule=PathPrefix(`/api/v1/preview/`)",
    "traefik.http.routers.preview-api.entrypoints=internal",
    "traefik.http.routers.preview-docs.rule="
    "PathPrefix(`/api/v1/preview/docs`) || PathPrefix(`/api/v1/preview/schema`)",
    "traefik.http.routers.preview-docs.entrypoints=web",
    "traefik.http.routers.preview-docs.middlewares=api-limit@docker",
]


def when_ready(server: Any) -> None:
    """Listening: add this container to Consul, with the port Gunicorn bound."""
    register(SERVICE, server.LISTENERS[0].getsockname()[1], TAGS)
