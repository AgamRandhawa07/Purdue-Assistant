"""Configuration management for Purdue Assistant.

This module loads and validates environment variables using Pydantic's
``BaseSettings``.  It is the single place that reads from the environment;
no other module should call ``os.environ`` or ``dotenv`` directly.

How it works
------------
Pydantic ``BaseSettings`` reads values from the environment (and from a ``.env``
file if one is present) and validates them against the declared field types and
constraints.  If a required variable is missing or a value fails validation, a
``ValidationError`` is raised immediately at startup — not silently mid-request.

Why credentials are ``SecretStr``
-----------------------------------
Pydantic's ``SecretStr`` type wraps a string so its value is never included in
``repr()`` or ``str()`` output.  This means credentials cannot accidentally
appear in log messages, exception tracebacks, or ``print()`` calls.  You must
call ``.get_secret_value()`` explicitly when you actually need the raw string.

Why Brightspace credentials are optional
-----------------------------------------
The server currently reads from a local sample fixture.  Making
``BRIGHTSPACE_CLIENT_ID`` and ``BRIGHTSPACE_CLIENT_SECRET`` optional means the
server starts and all existing tools work without any ``.env`` file.  The HTTP
client will refuse to make authenticated requests if credentials are absent, but
the rest of the application is unaffected.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import AnyHttpUrl, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables or a .env file.

    All Brightspace credentials are optional so the application can start and
    serve sample-data tools without any real credentials present.
    """

    model_config = SettingsConfigDict(
        # Read from .env if it exists; silently ignore if it doesn't.
        env_file=".env",
        env_file_encoding="utf-8",
        # Disallow extra environment variables from leaking into the model.
        extra="ignore",
        # Field names map to env vars of the same name, uppercased by default.
        case_sensitive=False,
    )

    # -------------------------------------------------------------------------
    # Brightspace connection
    # -------------------------------------------------------------------------

    brightspace_base_url: AnyHttpUrl = Field(
        default="https://purdue.brightspace.com",  # type: ignore[assignment]
        description="Base URL of the Brightspace instance.",
    )

    brightspace_client_id: str | None = Field(
        default=None,
        description="OAuth 2.0 client_id issued during app registration.",
    )

    brightspace_client_secret: SecretStr | None = Field(
        default=None,
        description="OAuth 2.0 client_secret issued during app registration.",
    )

    brightspace_redirect_uri: AnyHttpUrl | None = Field(
        default=None,
        description="Redirect URI registered with the OAuth 2.0 application.",
    )

    # -------------------------------------------------------------------------
    # HTTP client behaviour
    # -------------------------------------------------------------------------

    brightspace_timeout_seconds: float = Field(
        default=30.0,
        ge=1.0,
        le=300.0,
        description="Timeout in seconds for Brightspace HTTP requests.",
    )

    # -------------------------------------------------------------------------
    # Application settings
    # -------------------------------------------------------------------------

    log_level: str = Field(
        default="INFO",
        description="Python logging level (DEBUG, INFO, WARNING, ERROR).",
    )

    # -------------------------------------------------------------------------
    # Validators
    # -------------------------------------------------------------------------

    @field_validator("log_level", mode="before")
    @classmethod
    def _normalise_log_level(cls, v: object) -> object:
        """Uppercase the log level so 'info' and 'INFO' are both accepted."""
        if isinstance(v, str):
            return v.upper()
        return v

    @field_validator("log_level")
    @classmethod
    def _validate_log_level(cls, v: str) -> str:
        valid = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        if v not in valid:
            raise ValueError(f"log_level must be one of {valid!r}, got '{v}'")
        return v

    # -------------------------------------------------------------------------
    # Convenience properties
    # -------------------------------------------------------------------------

    @property
    def has_brightspace_credentials(self) -> bool:
        """Return True if both client_id and client_secret are configured."""
        return self.brightspace_client_id is not None and self.brightspace_client_secret is not None

    @property
    def brightspace_base_url_str(self) -> str:
        """Return the base URL as a plain string, without a trailing slash."""
        return str(self.brightspace_base_url).rstrip("/")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the application settings, loading them once and caching the result.

    Use this function everywhere settings are needed rather than constructing
    ``Settings()`` directly; it ensures the ``.env`` file is read only once and
    that all callers share the same instance.

    Call ``get_settings.cache_clear()`` in tests to reload settings with
    different environment variables.
    """
    return Settings()
