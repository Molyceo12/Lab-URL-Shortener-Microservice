"""The JWT the main app signs to call other services."""

import jwt
import pytest

from url_shortener.network.service_token import service_token


def test_token_names_issuer_and_audience(service_keys: tuple[str, str]) -> None:
    """Signed RS256 by ``main-app`` for the given service, valid 60 s, no user data."""
    claims = jwt.decode(
        service_token("preview"),
        service_keys[1],
        algorithms=["RS256"],
        audience="preview",
        issuer="main-app",
    )
    assert claims["exp"] - claims["iat"] == 60
    assert set(claims) == {"iss", "aud", "iat", "exp"}


def test_token_for_one_service_fails_for_another(service_keys: tuple[str, str]) -> None:
    """A preview token is refused by a check for any other audience."""
    with pytest.raises(jwt.InvalidAudienceError):
        jwt.decode(
            service_token("preview"),
            service_keys[1],
            algorithms=["RS256"],
            audience="billing",
        )
