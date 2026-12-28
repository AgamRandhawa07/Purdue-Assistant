"""Tests for purdue_assistant.config.

Verifies that Settings loads, validates, and enforces security constraints
correctly.  Each test manipulates environment variables in isolation using
pytest's monkeypatch fixture, then clears the lru_cache so the next call to
get_settings() re-reads the environment.
"""

from __future__ import annotations

import pytest

from purdue_assistant.config import Settings, get_settings

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _clear_cache() -> None:
    """Clear the get_settings() cache so tests do not share state."""
    get_settings.cache_clear()


# ---------------------------------------------------------------------------
# Default / no-credentials configuration
# ---------------------------------------------------------------------------


def test_default_settings_load_without_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Settings loads successfully with no environment variables set."""
    # Remove any Brightspace vars that might be in the real environment.
    for key in (
        "BRIGHTSPACE_BASE_URL",
        "BRIGHTSPACE_CLIENT_ID",
        "BRIGHTSPACE_CLIENT_SECRET",
        "BRIGHTSPACE_REDIRECT_URI",
        "LOG_LEVEL",
    ):
        monkeypatch.delenv(key, raising=False)
    _clear_cache()
    s = Settings()
    assert s.brightspace_base_url_str == "https://purdue.brightspace.com"
    assert s.brightspace_client_id is None
    assert s.brightspace_client_secret is None
    assert s.log_level == "INFO"


def test_has_brightspace_credentials_false_by_default() -> None:
    """has_brightspace_credentials is False when no credentials are configured."""
    s = Settings()
    assert s.has_brightspace_credentials is False


def test_has_brightspace_credentials_true_when_both_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """has_brightspace_credentials is True when both id and secret are set."""
    monkeypatch.setenv("BRIGHTSPACE_CLIENT_ID", "test-client-id")
    monkeypatch.setenv("BRIGHTSPACE_CLIENT_SECRET", "test-secret")
    _clear_cache()
    s = Settings()
    assert s.has_brightspace_credentials is True


def test_has_brightspace_credentials_false_when_only_id_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """has_brightspace_credentials is False when only client_id is set."""
    monkeypatch.setenv("BRIGHTSPACE_CLIENT_ID", "test-id")
    monkeypatch.delenv("BRIGHTSPACE_CLIENT_SECRET", raising=False)
    _clear_cache()
    s = Settings()
    assert s.has_brightspace_credentials is False


# ---------------------------------------------------------------------------
# Base URL
# ---------------------------------------------------------------------------


def test_base_url_default() -> None:
    """The default base URL points to Purdue Brightspace."""
    s = Settings()
    assert "purdue.brightspace.com" in s.brightspace_base_url_str


def test_base_url_no_trailing_slash(monkeypatch: pytest.MonkeyPatch) -> None:
    """brightspace_base_url_str strips trailing slashes."""
    monkeypatch.setenv("BRIGHTSPACE_BASE_URL", "https://purdue.brightspace.com/")
    _clear_cache()
    s = Settings()
    assert not s.brightspace_base_url_str.endswith("/")


def test_custom_base_url_accepted(monkeypatch: pytest.MonkeyPatch) -> None:
    """A valid custom base URL is accepted."""
    monkeypatch.setenv("BRIGHTSPACE_BASE_URL", "https://example.brightspace.com")
    _clear_cache()
    s = Settings()
    assert "example.brightspace.com" in s.brightspace_base_url_str


def test_invalid_base_url_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    """A non-URL string for BRIGHTSPACE_BASE_URL raises ValidationError."""
    from pydantic import ValidationError

    monkeypatch.setenv("BRIGHTSPACE_BASE_URL", "not-a-url")
    _clear_cache()
    with pytest.raises(ValidationError):
        Settings()


# ---------------------------------------------------------------------------
# Credentials — SecretStr security
# ---------------------------------------------------------------------------


def test_client_secret_is_secret_str(monkeypatch: pytest.MonkeyPatch) -> None:
    """The client secret is stored as SecretStr and not exposed in repr."""
    monkeypatch.setenv("BRIGHTSPACE_CLIENT_SECRET", "super-secret-value")
    _clear_cache()
    s = Settings()
    # The raw value must not appear in str() or repr() of the Settings object.
    assert "super-secret-value" not in repr(s)
    assert "super-secret-value" not in str(s)


def test_client_secret_accessible_via_get_secret_value(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The secret value is retrievable with .get_secret_value()."""
    monkeypatch.setenv("BRIGHTSPACE_CLIENT_SECRET", "my-secret")
    _clear_cache()
    s = Settings()
    assert s.brightspace_client_secret is not None
    assert s.brightspace_client_secret.get_secret_value() == "my-secret"


def test_client_id_is_plain_string(monkeypatch: pytest.MonkeyPatch) -> None:
    """The client_id is a plain string (it is not a secret)."""
    monkeypatch.setenv("BRIGHTSPACE_CLIENT_ID", "my-client-id")
    _clear_cache()
    s = Settings()
    assert s.brightspace_client_id == "my-client-id"


# ---------------------------------------------------------------------------
# Timeout
# ---------------------------------------------------------------------------


def test_default_timeout() -> None:
    """The default timeout is 30 seconds."""
    s = Settings()
    assert s.brightspace_timeout_seconds == 30.0


def test_custom_timeout_accepted(monkeypatch: pytest.MonkeyPatch) -> None:
    """A custom timeout within bounds is accepted."""
    monkeypatch.setenv("BRIGHTSPACE_TIMEOUT_SECONDS", "60")
    _clear_cache()
    s = Settings()
    assert s.brightspace_timeout_seconds == 60.0


def test_timeout_below_minimum_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    """A timeout less than 1 second raises ValidationError."""
    from pydantic import ValidationError

    monkeypatch.setenv("BRIGHTSPACE_TIMEOUT_SECONDS", "0")
    _clear_cache()
    with pytest.raises(ValidationError):
        Settings()


# ---------------------------------------------------------------------------
# Log level
# ---------------------------------------------------------------------------


def test_default_log_level() -> None:
    """The default log level is INFO."""
    s = Settings()
    assert s.log_level == "INFO"


def test_log_level_case_insensitive(monkeypatch: pytest.MonkeyPatch) -> None:
    """Log level is normalised to uppercase."""
    monkeypatch.setenv("LOG_LEVEL", "debug")
    _clear_cache()
    s = Settings()
    assert s.log_level == "DEBUG"


def test_invalid_log_level_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    """An unrecognised log level raises ValidationError."""
    from pydantic import ValidationError

    monkeypatch.setenv("LOG_LEVEL", "VERBOSE")
    _clear_cache()
    with pytest.raises(ValidationError):
        Settings()


# ---------------------------------------------------------------------------
# get_settings() caching
# ---------------------------------------------------------------------------


def test_get_settings_returns_same_instance() -> None:
    """get_settings() returns the same object on repeated calls (lru_cache)."""
    _clear_cache()
    a = get_settings()
    b = get_settings()
    assert a is b


def test_get_settings_cache_clear_reloads(monkeypatch: pytest.MonkeyPatch) -> None:
    """After cache_clear(), get_settings() re-reads the environment."""
    _clear_cache()
    monkeypatch.setenv("LOG_LEVEL", "WARNING")
    s = get_settings()
    assert s.log_level == "WARNING"

    monkeypatch.setenv("LOG_LEVEL", "ERROR")
    _clear_cache()
    s2 = get_settings()
    assert s2.log_level == "ERROR"
