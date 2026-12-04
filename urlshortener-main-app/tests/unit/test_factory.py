"""Tests for the application factory."""

import importlib
import os
from pathlib import Path
from types import ModuleType

import pytest

from url_shortener import factory


@pytest.fixture(name="clean_env")
def fixture_clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """No settings chosen yet; monkeypatch removes what the factory sets."""
    for name in ("DJANGO_SETTINGS_MODULE", "ENV_FILE"):
        monkeypatch.setenv(name, "")
        monkeypatch.delenv(name)


@pytest.mark.usefixtures("clean_env")
@pytest.mark.parametrize(
    ("mode", "env_file", "settings_module"),
    [
        (None, None, "url_shortener.settings.prod"),
        ("prod", None, "url_shortener.settings.prod"),
        ("dev", ".env.dev", "url_shortener.settings.dev"),
    ],
)
def test_mode_picks_the_settings_and_env_file(
    mode: str | None, env_file: str | None, settings_module: str
) -> None:
    """No mode → production; ``"dev"`` → dev settings and its env file."""
    factory.create_app(mode, env_file)
    assert os.environ["DJANGO_SETTINGS_MODULE"] == settings_module
    assert os.environ.get("ENV_FILE") == env_file


@pytest.mark.parametrize(("mode", "expected"), [("dev", "dev"), (None, "prod")])
def test_a_mode_wins_else_the_environment_is_kept(
    monkeypatch: pytest.MonkeyPatch, mode: str | None, expected: str
) -> None:
    """``create_app('dev')`` beats the image's value; ``create_app()`` keeps it."""
    monkeypatch.setenv("DJANGO_SETTINGS_MODULE", "url_shortener.settings.prod")
    factory.create_app(mode)
    assert os.environ["DJANGO_SETTINGS_MODULE"] == f"url_shortener.settings.{expected}"


def test_unknown_mode_stops_the_app() -> None:
    """A typo in the mode fails loudly instead of starting with wrong settings."""
    with pytest.raises(KeyError):
        factory.create_app("staging")


def test_settings_read_the_named_env_file(
    reload_base: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """``ENV_FILE`` makes the settings read that file instead of ``.env``."""
    env_file = tmp_path / ".env.test"
    env_file.write_text(
        "SECRET_KEY=from-the-named-file-and-long-enough-for-the-check\n"
        "PREVIEW_SERVICE_URL=http://traefik:8080\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.setenv("ENV_FILE", str(env_file))
    importlib.reload(reload_base)
    assert reload_base.SECRET_KEY == "from-the-named-file-and-long-enough-for-the-check"
