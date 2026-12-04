"""Random short codes: nothing in a code leads back to its row, so links can't be listed."""  # noqa: E501

import secrets
import string

from django.db import IntegrityError, transaction

from shortener.models import ShortURL

CODE_LENGTH = 7
ALPHABET = string.ascii_letters + string.digits  # 62**7 ≈ 3.5 trillion codes
TRIES = 5


def new_code() -> str:
    """Seven random letters and digits."""
    return "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))


def assign_code(url: ShortURL) -> None:
    """Give ``url`` a random code; on the rare clash with a taken one, draw again."""
    for _ in range(TRIES):
        url.short_code = new_code()
        try:
            with transaction.atomic():
                url.save(update_fields=["short_code"])
            return
        except IntegrityError:
            continue
    raise RuntimeError("No free short code after several tries.")
