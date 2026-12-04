"""Celery app: runs background tasks (clicks, nightly archive) from RabbitMQ."""

from typing import Any

from celery import Celery
from celery.signals import worker_process_init

from url_shortener.network.tracing import setup_tracing

app = Celery("url_shortener")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()


@worker_process_init.connect
def _trace_worker(**_: Any) -> None:
    """Each worker process sends its task spans to Jaeger."""
    setup_tracing()
