"""Celery app: runs background tasks (clicks, nightly archive) from the Redis queue."""

import os

from celery import Celery

# Same default as manage.py; the Docker image sets prod itself.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "url_shortener.settings.dev")

app = Celery("url_shortener")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
