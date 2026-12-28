"""Tests for purdue_assistant.brightspace_client.

All HTTP calls are intercepted by httpx's MockTransport so no real network
requests are made.  Tests verify correct URL construction, authentication
header injection, response parsing, and all error paths.
"""

from __future__ import annotations

import json

import httpx
import pytest

from purdue_assistant.brightspace_client import (
    BrightspaceAPIError,
    BrightspaceAuthError,
    BrightspaceClient,
    BrightspaceConnectionError,
)
from purdue_assistant.config import Settings

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_BASE = "https://purdue.brightspace.com"
_VERSION = "1.49"
_TOKEN = "fake-access-token"

_WHOAMI_RESPONSE = {
    "Identifier": "12345",
    "FirstName": "Agam",
    "LastName": "Randhawa",
    "UniqueName": "randhawa",
    "ProfileIdentifier": "abc",
}

_ENROLLMENTS_RESPONSE = {
    "PagingInfo": {"Bookmark": "", "HasMoreItems": False},
    "Items": [
        {
            "OrgUnit": {
                "Id": 999001,
                "Type": {"Id": 3, "Code": "Course Offering", "Name": "Course Offering"},
                "Name": "CS 24300 Artificial Intelligence Basics",
                "Code": "CS24300-SP25",
            },
            "Access": {"IsActive": True, "StartDate": None, "EndDate": None},
        }
    ],
}


def _make_transport(
    status_code: int,
    body: object = None,
    *,
    raise_exc: type[httpx.RequestError] | None = None,
) -> httpx.MockTransport:
    """Return an httpx MockTransport that responds with the given status and body.

    If ``raise_exc`` is provided, the transport raises that exception class
    instead of returning a response (simulates network errors).
    """
    if raise_exc is not None:

        def _handler(request: httpx.Request) -> httpx.Response:
            raise raise_exc(message="simulated error", request=request)
    else:
        encoded = json.dumps(body).encode() if body is not None else b""

        def _handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(status_code, content=encoded)

    return httpx.MockTransport(_handler)


def _make_client(
    status_code: int = 200,
    body: object = None,
    *,
    raise_exc: type[httpx.RequestError] | None = None,
    token: str | None = _TOKEN,
    settings: Settings | None = None,
) -> BrightspaceClient:
    """Construct a BrightspaceClient backed by a mock HTTP transport."""
    transport = _make_transport(status_code, body, raise_exc=raise_exc)
    http_client = httpx.Client(transport=transport)
    return BrightspaceClient(
        access_token=token,
        settings=settings or Settings(),
        http_client=http_client,
    )


# ---------------------------------------------------------------------------
# Construction and URL building
# ---------------------------------------------------------------------------


def test_default_api_version() -> None:
    """The default API version is 1.49."""
    client = BrightspaceClient(access_token=_TOKEN, settings=Settings())
    assert client.API_VERSION == "1.49"


def test_api_url_construction() -> None:
    """_api_url builds the correct absolute URL."""
    client = BrightspaceClient(access_token=_TOKEN, settings=Settings())
    url = client._api_url("users/whoami")
    assert url == f"{_BASE}/d2l/api/lp/{_VERSION}/users/whoami"


def test_api_url_strips_leading_slash() -> None:
    """_api_url strips a leading slash from the path."""
    client = BrightspaceClient(access_token=_TOKEN, settings=Settings())
    assert client._api_url("/users/whoami") == client._api_url("users/whoami")


def test_custom_api_version() -> None:
    """A custom API version is reflected in the URL."""
    client = BrightspaceClient(access_token=_TOKEN, settings=Settings(), api_version="1.52")
    url = client._api_url("users/whoami")
    assert "/lp/1.52/" in url


# ---------------------------------------------------------------------------
# Authentication header
# ---------------------------------------------------------------------------


def test_auth_headers_contain_bearer_token() -> None:
    """_auth_headers returns the Authorization: Bearer header."""
    client = BrightspaceClient(access_token="my-token", settings=Settings())
    headers = client._auth_headers()
    assert headers["Authorization"] == "Bearer my-token"


def test_auth_headers_raises_without_token() -> None:
    """_auth_headers raises BrightspaceAuthError when no token is set."""
    client = BrightspaceClient(access_token=None, settings=Settings())
    with pytest.raises(BrightspaceAuthError, match="No access token"):
        client._auth_headers()


# ---------------------------------------------------------------------------
# get_whoami — success path
# ---------------------------------------------------------------------------


def test_get_whoami_returns_dict() -> None:
    """get_whoami returns a dict on a 200 response."""
    client = _make_client(200, _WHOAMI_RESPONSE)
    result = client.get_whoami()
    assert isinstance(result, dict)


def test_get_whoami_parses_fields() -> None:
    """get_whoami correctly parses the response body."""
    client = _make_client(200, _WHOAMI_RESPONSE)
    result = client.get_whoami()
    assert result["Identifier"] == "12345"
    assert result["FirstName"] == "Agam"
    assert result["UniqueName"] == "randhawa"


# ---------------------------------------------------------------------------
# get_my_enrollments — success path
# ---------------------------------------------------------------------------


def test_get_my_enrollments_returns_dict() -> None:
    """get_my_enrollments returns a dict on a 200 response."""
    client = _make_client(200, _ENROLLMENTS_RESPONSE)
    result = client.get_my_enrollments()
    assert isinstance(result, dict)


def test_get_my_enrollments_items_present() -> None:
    """get_my_enrollments result contains the Items list."""
    client = _make_client(200, _ENROLLMENTS_RESPONSE)
    result = client.get_my_enrollments()
    assert "Items" in result
    assert len(result["Items"]) == 1


# ---------------------------------------------------------------------------
# Authentication failures (401, 403)
# ---------------------------------------------------------------------------


def test_401_raises_auth_error() -> None:
    """A 401 response raises BrightspaceAuthError."""
    client = _make_client(401, {"Message": "Unauthorized"})
    with pytest.raises(BrightspaceAuthError, match="Authentication failed"):
        client.get_whoami()


def test_403_raises_auth_error() -> None:
    """A 403 response raises BrightspaceAuthError."""
    client = _make_client(403, {"Message": "Forbidden"})
    with pytest.raises(BrightspaceAuthError, match="Authentication failed"):
        client.get_whoami()


def test_no_token_raises_auth_error_before_request() -> None:
    """With no token, BrightspaceAuthError is raised before any HTTP request."""
    client = _make_client(200, _WHOAMI_RESPONSE, token=None)
    with pytest.raises(BrightspaceAuthError, match="No access token"):
        client.get_whoami()


def test_auth_error_mentions_scopes() -> None:
    """The 401 error message mentions scopes to help diagnose the issue."""
    client = _make_client(403, {})
    with pytest.raises(BrightspaceAuthError, match="scope"):
        client.get_whoami()


# ---------------------------------------------------------------------------
# API errors (non-auth HTTP errors)
# ---------------------------------------------------------------------------


def test_404_raises_api_error() -> None:
    """A 404 response raises BrightspaceAPIError with the status code."""
    client = _make_client(404, {"Message": "Not Found"})
    with pytest.raises(BrightspaceAPIError) as exc_info:
        client.get_whoami()
    assert exc_info.value.status_code == 404


def test_500_raises_api_error() -> None:
    """A 500 response raises BrightspaceAPIError."""
    client = _make_client(500, {"Message": "Internal Server Error"})
    with pytest.raises(BrightspaceAPIError) as exc_info:
        client.get_whoami()
    assert exc_info.value.status_code == 500


def test_api_error_includes_status_in_message() -> None:
    """The BrightspaceAPIError str includes the HTTP status code."""
    client = _make_client(422, {"Message": "Unprocessable"})
    with pytest.raises(BrightspaceAPIError, match="422"):
        client.get_whoami()


def test_api_error_extracts_message_from_body() -> None:
    """BrightspaceAPIError.message contains the 'Message' field from the body."""
    client = _make_client(400, {"Message": "Bad query parameter"})
    with pytest.raises(BrightspaceAPIError) as exc_info:
        client.get_whoami()
    assert "Bad query parameter" in exc_info.value.message


# ---------------------------------------------------------------------------
# Network / connection errors
# ---------------------------------------------------------------------------


def test_timeout_raises_connection_error() -> None:
    """An httpx.TimeoutException raises BrightspaceConnectionError."""
    client = _make_client(raise_exc=httpx.TimeoutException)
    with pytest.raises(BrightspaceConnectionError, match="timed out"):
        client.get_whoami()


def test_connect_error_raises_connection_error() -> None:
    """An httpx.ConnectError raises BrightspaceConnectionError."""
    client = _make_client(raise_exc=httpx.ConnectError)
    with pytest.raises(BrightspaceConnectionError, match="connect"):
        client.get_whoami()


def test_connection_error_message_contains_base_url() -> None:
    """The ConnectError message includes the configured base URL."""
    client = _make_client(raise_exc=httpx.ConnectError)
    with pytest.raises(BrightspaceConnectionError) as exc_info:
        client.get_whoami()
    assert "purdue.brightspace.com" in str(exc_info.value)


# ---------------------------------------------------------------------------
# Exception hierarchy
# ---------------------------------------------------------------------------


def test_auth_error_is_brightspace_error() -> None:
    """BrightspaceAuthError inherits from BrightspaceError."""
    exc = BrightspaceAuthError("test")
    assert isinstance(exc, BrightspaceAuthError)
    from purdue_assistant.brightspace_client import BrightspaceError

    assert isinstance(exc, BrightspaceError)


def test_api_error_stores_status_code() -> None:
    """BrightspaceAPIError exposes status_code as an attribute."""
    exc = BrightspaceAPIError(404, "not found")
    assert exc.status_code == 404
    assert exc.message == "not found"


def test_connection_error_is_brightspace_error() -> None:
    """BrightspaceConnectionError inherits from BrightspaceError."""
    from purdue_assistant.brightspace_client import BrightspaceError

    exc = BrightspaceConnectionError("test")
    assert isinstance(exc, BrightspaceError)
