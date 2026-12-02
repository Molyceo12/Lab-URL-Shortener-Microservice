"""Shared constants and types."""

from typing import TypedDict

REQUEST_TIMEOUT = 10  # seconds
MAX_REDIRECTS = 5
MAX_CONTENT_BYTES = 2 * 1024 * 1024  # 2 MB
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; URLPreview/1.0)"}
ALLOWED_SCHEMES = {"http", "https"}
ICON_RELS = {"icon", "apple-touch-icon"}


class PreviewData(TypedDict):
    """What a preview returns."""

    title: str
    description: str
    favicon: str
