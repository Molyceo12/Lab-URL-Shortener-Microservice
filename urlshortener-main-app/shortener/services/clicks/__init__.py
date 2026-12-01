"""Record a visit to a short URL."""

from shortener.services.geo import locate

from .add_click import add_click
from .click_details import ClickDetails
from .flush import flush
from .flush_batch import flush_batch

__all__ = [
    "ClickDetails",
    "add_click",
    "flush_batch",
    "flush",
    "locate",
]
