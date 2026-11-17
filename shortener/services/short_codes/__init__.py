"""Short codes, creating and updating short URLs, and their tags."""

from shortener.services.short_codes.codes import CODE_LENGTH, code_for
from shortener.services.short_codes.create import create_short_url
from shortener.services.short_codes.tags import set_tags
from shortener.services.short_codes.update import update_short_url

__all__ = [
    "CODE_LENGTH",
    "code_for",
    "create_short_url",
    "set_tags",
    "update_short_url",
]
