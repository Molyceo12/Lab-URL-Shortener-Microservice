"""Tests for the project settings and its entry points."""

import copy
import importlib
import json
import logging
import logging.config
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import decouple
import pytest
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


def test_values_come_from_the_environment(
    reload_base: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Environment variables set the secret key and the allowed hosts."""
    monkeypatch.setenv("SECRET_KEY", "from-env-" + "x" * 32)
    monkeypatch.setenv("ALLOWED_HOSTS", "example.com,api.example.com")
    importlib.reload(reload_base)
    assert reload_base.SECRET_KEY == "from-env-" + "x" * 32
    assert reload_base.ALLOWED_HOSTS == [
        "example.com",
        "api.example.com",
        "web",
        "web-dev",
    ]


def test_missing_secret_key_stops_the_app(
    reload_base: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With no ``SECRET_KEY`` anywhere, loading the settings fails."""
    monkeypatch.setattr(decouple, "config", decouple.Config(decouple.RepositoryEmpty()))
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(decouple.UndefinedValueError, match="SECRET_KEY"):
        importlib.reload(reload_base)


def test_short_secret_key_stops_the_app(
    reload_base: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``SECRET_KEY`` signs the JWTs: under 32 characters the app refuses to start."""
    monkeypatch.setenv("SECRET_KEY", "x" * 31)
    with pytest.raises(ImproperlyConfigured, match="at least 32 characters"):
        importlib.reload(reload_base)


HTTPS_OFF = {
    "SECURE_SSL_REDIRECT": "False",
    "SECURE_COOKIES": "False",
    "SECURE_HSTS_SECONDS": "0",
}
HTTPS_ON = {
    "SECURE_SSL_REDIRECT": "True",
    "SECURE_COOKIES": "True",
    "SECURE_HSTS_SECONDS": "3600",
}


@pytest.mark.parametrize(("env", "on"), [(HTTPS_OFF, False), (HTTPS_ON, True)])
def test_prod_https_settings_come_from_env(
    monkeypatch: pytest.MonkeyPatch, env: dict[str, str], on: bool
) -> None:
    """Off for local Docker (plain HTTP); ``.env`` turns them on behind HTTPS."""
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    prod = importlib.reload(importlib.import_module("url_shortener.settings.prod"))
    assert prod.SECURE_SSL_REDIRECT is on
    assert prod.SESSION_COOKIE_SECURE is prod.CSRF_COOKIE_SECURE is on
    assert (prod.SECURE_HSTS_SECONDS > 0) is on


def test_entry_points_work(monkeypatch: pytest.MonkeyPatch) -> None:
    """WSGI exposes ``application``; ``manage.py check`` runs."""
    assert callable(importlib.import_module("url_shortener.wsgi").application)
    manage = importlib.import_module("manage")
    monkeypatch.setattr(sys, "argv", ["manage.py", "check"])
    manage.main()


def test_logs_are_saved_to_a_file_as_json(tmp_path: Path) -> None:
    """Our ``LOGGING`` writes every logger to the file, one JSON object per line.

    The file is moved to ``tmp_path``, so the real ``logs/app.log`` (and old
    lines in it) play no part; the root handlers are put back afterwards.
    """
    config: dict[str, Any] = copy.deepcopy(settings.LOGGING)
    config["handlers"]["file"]["filename"] = tmp_path / "app.log"
    root = logging.getLogger()
    saved = root.handlers[:]
    logging.config.dictConfig(config)
    try:
        logging.getLogger("tests").warning("log file check")
    finally:
        for handler in root.handlers:
            handler.close()
        root.handlers[:] = saved
    line = (tmp_path / "app.log").read_text(encoding="utf-8").splitlines()[-1]
    record = json.loads(line)
    assert (record["levelname"], record["name"], record["message"]) == (
        "WARNING",
        "tests",
        "log file check",
    )
