"""Short codes made from the row's ID."""

import string

from sqids import Sqids

CODE_LENGTH = 7
_SQIDS = Sqids(alphabet=string.ascii_letters + string.digits, min_length=CODE_LENGTH)


def code_for(pk: int) -> str:
    """The row's ID scrambled by Sqids: unique because the ID is."""
    return str(_SQIDS.encode([pk]))
