"""Buffer a click; flush immediately when the batch is full."""

from shortener.services.clicks.click_details import ClickDetails
from shortener.services.clicks.flush import _buffer, _lock
from shortener.services.clicks.flush_batch import flush_batch
from shortener.services.utils.timer import _start_timer

BATCH_SIZE = 20


def add_click(url_id: int, details: ClickDetails) -> None:
    """Buffer a click; flush immediately when the batch is full."""
    _start_timer()
    with _lock:
        _buffer.append((url_id, details))
        ready = len(_buffer) >= BATCH_SIZE
        batch = list(_buffer)
        if ready:
            _buffer.clear()

    if ready:
        flush_batch(batch)
