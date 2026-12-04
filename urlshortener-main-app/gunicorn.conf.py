"""Gunicorn reads this on start."""

import os
import shutil
from typing import Any

from url_shortener.network.consul import register

SERVICE = "main"
# Traefik builds this container's route from these tags (read through Consul).
TAGS = [
    "traefik.enable=true",
    "traefik.http.routers.main.rule=PathPrefix(`/`)",
    "traefik.http.routers.main.priority=1",
    "traefik.http.routers.main.entrypoints=web",
    "traefik.http.routers.main.middlewares=api-limit@docker",
]


def on_starting(_server: Any) -> None:
    """Empty the metrics folder, so counts from a previous run don't come back."""
    folder = os.environ.get("PROMETHEUS_MULTIPROC_DIR")
    if folder:
        shutil.rmtree(folder, ignore_errors=True)
        os.makedirs(folder)


def when_ready(server: Any) -> None:
    """Listening: add this container to Consul, with the port Gunicorn bound."""
    register(SERVICE, server.LISTENERS[0].getsockname()[1], TAGS)
