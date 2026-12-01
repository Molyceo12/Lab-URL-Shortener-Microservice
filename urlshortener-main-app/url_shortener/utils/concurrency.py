"""Run independent ORM queries at the same time, each in its own thread."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from django.db import connection


def _in_thread(function: Callable[[], Any]) -> Any:
    """Run one function, then close this thread's own database connection."""
    try:
        return function()
    finally:
        connection.close()


def run_together(*functions: Callable[[], Any]) -> list[Any]:
    """Results in the same order; one by one inside a transaction.

    Other threads use other connections, which can't see uncommitted rows.
    """
    if connection.in_atomic_block:
        return [function() for function in functions]
    with ThreadPoolExecutor(max_workers=len(functions)) as pool:
        return list(pool.map(_in_thread, functions))
