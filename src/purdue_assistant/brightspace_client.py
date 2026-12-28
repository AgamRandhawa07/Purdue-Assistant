"""Minimal read-only HTTP client for the Brightspace LP (Valence) API.

Purpose and scope
-----------------
This module provides a thin HTTPX-based wrapper around Brightspace API calls.
It handles the low-level concerns — building request URLs, sending the
``Authorization: Bearer`` header, parsing JSON responses, and translating HTTP
and network errors into application-level exceptions — so the rest of the
application deals only with the data.

**This client does not implement the OAuth 2.0 flow.**  It assumes a valid
access token has already been obtained through the Authorization Code Grant
flow (user logs in via browser, approves Duo 2FA, and the app receives a
token).  Token acquisition is deferred to a later phase.

What is not implemented yet
----------------------------
- OAuth 2.0 Authorization Code Grant redirect flow.
- Token refresh (using a refresh token to get a new access token).
- Writing or modifying any Brightspace data (this client is read-only).
- Paging through multi-page result sets (Brightspace uses bookmark-based
  paging; a single page is returned for now).

API version
-----------
The client targets **LP API version 1.49**, the minimum that supports the
``/enrollments/myenrollments/`` endpoint with the ``enrollment:own_enrollment:read``
scope.  The version is exposed as ``BrightspaceClient.API_VERSION`` and can be
overridden at construction time for testing or future upgrades.

Error handling
--------------
All errors surface as one of three application exceptions (defined below):

- ``BrightspaceAuthError`` — 401 or 403 responses.  The access token is
  missing, expired, or lacks the required scopes.
- ``BrightspaceAPIError`` — Any other non-2xx HTTP response.
- ``BrightspaceConnectionError`` — Network-level failures: timeout, DNS
  resolution failure, refused connection, TLS error.
"""

from __future__ import annotations

from typing import Any

import httpx

from purdue_assistant.config import Settings, get_settings

# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class BrightspaceError(Exception):
    """Base class for all Brightspace client errors."""


class BrightspaceAuthError(BrightspaceError):
    """Raised when the server returns 401 or 403.

    This means the access token is missing, expired, or the application does
    not have the OAuth scope required for the requested API action.
    """


class BrightspaceAPIError(BrightspaceError):
    """Raised for non-2xx HTTP responses other than 401/403.

    Attributes:
        status_code: The HTTP status code returned by the server.
        message: The error detail extracted from the response or a generic
            description derived from the status code.
    """

    def __init__(self, status_code: int, message: str) -> None:
        self.status_code = status_code
        self.message = message
        super().__init__(f"Brightspace API error {status_code}: {message}")


class BrightspaceConnectionError(BrightspaceError):
    """Raised for network-level failures: timeouts, DNS errors, TLS errors."""


# ---------------------------------------------------------------------------
# Client
# ---------------------------------------------------------------------------


class BrightspaceClient:
    """Read-only HTTP client for the Brightspace LP API.

    Usage::

        client = BrightspaceClient(access_token="eyJ...")
        whoami = client.get_whoami()
        enrollments = client.get_my_enrollments()

    The client is a plain synchronous object.  Async support can be added
    later using ``httpx.AsyncClient``.

    Args:
        access_token: A valid OAuth 2.0 bearer token.  If ``None``, the
            client can still be constructed (useful for testing configuration),
            but any API call will raise ``BrightspaceAuthError``.
        settings: Application settings.  Defaults to ``get_settings()``.
        api_version: LP API version string.  Defaults to ``"1.49"``.
        http_client: An ``httpx.Client`` instance to use for all requests.
            Injected here mainly to allow tests to substitute a mock transport.
            If ``None``, a fresh client is created using the configured timeout.
    """

    API_VERSION: str = "1.49"

    def __init__(
        self,
        access_token: str | None = None,
        settings: Settings | None = None,
        api_version: str | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._access_token = access_token
        self._api_version = api_version or self.API_VERSION
        self._base_url = self._settings.brightspace_base_url_str
        self._http_client = http_client or httpx.Client(
            timeout=httpx.Timeout(self._settings.brightspace_timeout_seconds)
        )

    # -------------------------------------------------------------------------
    # Internal helpers
    # -------------------------------------------------------------------------

    def _api_url(self, path: str) -> str:
        """Construct an absolute LP API URL from a relative path.

        Args:
            path: Path relative to the versioned API root, e.g.
                ``"users/whoami"``.  Leading slashes are stripped.

        Returns:
            Absolute URL string.
        """
        clean = path.lstrip("/")
        return f"{self._base_url}/d2l/api/lp/{self._api_version}/{clean}"

    def _auth_headers(self) -> dict[str, str]:
        """Return HTTP headers including the Bearer token.

        Raises:
            BrightspaceAuthError: If no access token has been provided.
        """
        if not self._access_token:
            raise BrightspaceAuthError(
                "No access token is configured. "
                "Complete the OAuth 2.0 Authorization Code Grant flow first."
            )
        return {"Authorization": f"Bearer {self._access_token}"}

    def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:  # noqa: ANN401
        """Send an authenticated GET request and return the parsed JSON body.

        Args:
            path: API path relative to the versioned root (e.g.
                ``"users/whoami"``).
            params: Optional query parameters.

        Returns:
            The JSON-decoded response body (a ``dict``, ``list``, or scalar).

        Raises:
            BrightspaceAuthError: On 401 or 403.
            BrightspaceAPIError: On any other non-2xx response.
            BrightspaceConnectionError: On network-level failures.
        """
        url = self._api_url(path)
        headers = self._auth_headers()

        try:
            response = self._http_client.get(url, headers=headers, params=params)
        except httpx.TimeoutException as exc:
            raise BrightspaceConnectionError(
                f"Request to Brightspace timed out after "
                f"{self._settings.brightspace_timeout_seconds}s: {url}"
            ) from exc
        except httpx.ConnectError as exc:
            raise BrightspaceConnectionError(
                f"Could not connect to Brightspace at {self._base_url}. "
                "Check the URL and your network connection."
            ) from exc
        except httpx.RequestError as exc:
            raise BrightspaceConnectionError(
                f"Network error when contacting Brightspace: {exc}"
            ) from exc

        if response.status_code in (401, 403):
            raise BrightspaceAuthError(
                f"Authentication failed (HTTP {response.status_code}). "
                "The access token may be missing, expired, or lack the required OAuth scopes."
            )

        if not response.is_success:
            # Try to extract a message from the response body.
            try:
                detail = response.json().get("Message", response.text[:200])
            except Exception:  # noqa: BLE001
                detail = response.text[:200]
            raise BrightspaceAPIError(response.status_code, detail)

        return response.json()

    # -------------------------------------------------------------------------
    # Public API methods
    # -------------------------------------------------------------------------

    def get_whoami(self) -> dict[str, Any]:
        """Return identity information for the currently authenticated user.

        This is the simplest possible API call and is useful for verifying
        that the access token is valid and that the connection works.

        Endpoint: ``GET /d2l/api/lp/<version>/users/whoami``

        Returns:
            A dictionary containing at minimum ``Identifier``, ``FirstName``,
            ``LastName``, and ``UniqueName``.

        Raises:
            BrightspaceAuthError: If the token is missing or invalid.
            BrightspaceAPIError: On non-2xx responses.
            BrightspaceConnectionError: On network errors.
        """
        return self._get("users/whoami")  # type: ignore[return-value]

    def get_my_enrollments(
        self,
        org_unit_type_id: int | None = None,
    ) -> dict[str, Any]:
        """Retrieve the first page of enrollments for the current user.

        Endpoint: ``GET /d2l/api/lp/<version>/enrollments/myenrollments/``

        Required OAuth scope: ``enrollment:own_enrollment:read``

        Args:
            org_unit_type_id: Optional.  Pass ``3`` to filter to course
                offerings only (excluding departments, organisations, etc.).

        Returns:
            A paged result set containing a list of ``MyOrgUnitInfo`` blocks.
            Paging is bookmark-based; only the first page is returned here.

        Raises:
            BrightspaceAuthError: If the token is missing or invalid.
            BrightspaceAPIError: On non-2xx responses.
            BrightspaceConnectionError: On network errors.
        """
        params: dict[str, Any] = {}
        if org_unit_type_id is not None:
            params["orgUnitTypeId"] = org_unit_type_id
        return self._get("enrollments/myenrollments/", params=params or None)  # type: ignore[return-value]
