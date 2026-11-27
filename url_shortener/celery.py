"""Celery app: runs background tasks (clicks, nightly archive) from the Redis queue."""

from celery import Celery

app = Celery("url_shortener")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
