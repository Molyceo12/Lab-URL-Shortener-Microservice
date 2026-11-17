"""Short codes, creating short URLs, and their tags."""

from shortener.services.short_codes.codes import CODE_LENGTH, code_for
from shortener.services.short_codes.create import create_short_url
from shortener.services.short_codes.tags import set_tags

__all__ = ["CODE_LENGTH", "code_for", "create_short_url", "set_tags"]
