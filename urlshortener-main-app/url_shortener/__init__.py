"""Django project: settings, root URLs, WSGI entry point and app factory."""

# Loaded with Django, so ``@shared_task`` binds to this app and its RabbitMQ broker.
from url_shortener.celery import app as celery_app

__all__ = ["celery_app"]
