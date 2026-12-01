"""Shared buffer state and flush entry point."""

import threading

from shortener.services.clicks.click_details import ClickDetails
from shortener.services.clicks.flush_batch import flush_batch

_buffer: list[tuple[int, ClickDetails]] = []
_lock = threading.Lock()


def flush() -> None:
    """Flush whatever is currently buffered."""
    with _lock:
        batch = list(_buffer)
        _buffer.clear()
    flush_batch(batch)
