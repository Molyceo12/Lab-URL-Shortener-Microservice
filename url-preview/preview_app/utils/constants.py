"""Fixed values: request headers, size and redirect limits, accepted schemes."""

MAX_REDIRECTS = 5
MAX_CONTENT_BYTES = 2 * 1024 * 1024  # 2 MB
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; URLPreview/1.0)"}
ALLOWED_SCHEMES = {"http", "https"}
ICON_RELS = {"icon", "apple-touch-icon"}
