"""Unit tests for centralized Settings."""

import pytest

from src._shared.infrastructure.config import Settings


def test_should_load_settings_from_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("JWT_ACCESS_TTL_MINUTES", "30")
    monkeypatch.setenv("APP_ENV", "testing")

    settings = Settings(_env_file=None)  # type: ignore[call-arg]

    assert settings.jwt_access_ttl_minutes == 30
    assert settings.app_env == "testing"
