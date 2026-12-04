"""Record a visit to a short URL.

``enqueue_click`` calls a Celery task, so it's imported from its own module: importing
it here would loop back through ``shortener.tasks``.
"""

from shortener.services.geo import locate

from .click_details import ClickDetails
from .flush_batch import flush_batch

__all__ = [
    "ClickDetails",
    "flush_batch",
    "locate",
]
