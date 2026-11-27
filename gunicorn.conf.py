"""Gunicorn reads this on start."""

import os
import shutil
from typing import Any


def on_starting(_server: Any) -> None:
    """Empty the metrics folder, so counts from a previous run don't come back."""
    folder = os.environ.get("PROMETHEUS_MULTIPROC_DIR")
    if folder:
        shutil.rmtree(folder, ignore_errors=True)
        os.makedirs(folder)
