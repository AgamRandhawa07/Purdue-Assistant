"""Tests for the Purdue Assistant MCP server.

These tests use the MCP SDK's in-process ``Client(server)`` pattern to exercise
the server without spawning a subprocess or opening a network port.  All tests
are offline and use fictional academic data.
"""

from __future__ import annotations

import json

from mcp.client.client import Client

from purdue_assistant import __version__
from purdue_assistant.server import mcp

# ---------------------------------------------------------------------------
# Tool discovery
# ---------------------------------------------------------------------------


async def test_server_exposes_three_tools() -> None:
    """The server must advertise exactly the three expected tools."""
    async with Client(mcp) as client:
        result = await client.list_tools()
        names = {t.name for t in result.tools}
    assert names == {"get_server_status", "echo", "get_enrolled_courses"}


async def test_tool_names_are_correct() -> None:
    """Each tool is registered under its expected name."""
    async with Client(mcp) as client:
        result = await client.list_tools()
        tool_map = {t.name: t for t in result.tools}
    assert "get_server_status" in tool_map
    assert "echo" in tool_map
    assert "get_enrolled_courses" in tool_map


# ---------------------------------------------------------------------------
# get_server_status
# ---------------------------------------------------------------------------


async def test_get_server_status_returns_json() -> None:
    """get_server_status returns a valid JSON string."""
    async with Client(mcp) as client:
        result = await client.call_tool("get_server_status", {})
    assert not result.is_error
    text = result.content[0].text
    payload = json.loads(text)  # must not raise
    assert isinstance(payload, dict)


async def test_get_server_status_contains_expected_fields() -> None:
    """The status payload includes name, version, and status."""
    async with Client(mcp) as client:
        result = await client.call_tool("get_server_status", {})
    payload = json.loads(result.content[0].text)
    assert payload["name"] == "Purdue Assistant"
    assert payload["version"] == __version__
    assert payload["status"] == "running"


async def test_get_server_status_version_matches_package() -> None:
    """The reported version matches purdue_assistant.__version__."""
    async with Client(mcp) as client:
        result = await client.call_tool("get_server_status", {})
    payload = json.loads(result.content[0].text)
    assert payload["version"] == __version__


# ---------------------------------------------------------------------------
# echo
# ---------------------------------------------------------------------------


async def test_echo_returns_input_unchanged() -> None:
    """echo returns exactly the string that was passed in."""
    async with Client(mcp) as client:
        result = await client.call_tool("echo", {"message": "hello purdue"})
    assert not result.is_error
    assert result.content[0].text == "hello purdue"


async def test_echo_empty_string() -> None:
    """echo handles an empty string without error."""
    async with Client(mcp) as client:
        result = await client.call_tool("echo", {"message": ""})
    assert result.content[0].text == ""


async def test_echo_special_characters() -> None:
    """echo round-trips a string containing special characters."""
    msg = "CS 243 — Systems Programming! 🎓"
    async with Client(mcp) as client:
        result = await client.call_tool("echo", {"message": msg})
    assert result.content[0].text == msg


# ---------------------------------------------------------------------------
# get_enrolled_courses
# ---------------------------------------------------------------------------


async def test_get_enrolled_courses_returns_json() -> None:
    """get_enrolled_courses returns a valid JSON string."""
    async with Client(mcp) as client:
        result = await client.call_tool("get_enrolled_courses", {})
    assert not result.is_error
    courses = json.loads(result.content[0].text)
    assert isinstance(courses, list)


async def test_get_enrolled_courses_non_empty() -> None:
    """The sample fixture contains at least one enrolled course."""
    async with Client(mcp) as client:
        result = await client.call_tool("get_enrolled_courses", {})
    courses = json.loads(result.content[0].text)
    assert len(courses) > 0


async def test_get_enrolled_courses_all_have_enrolled_status() -> None:
    """Every returned course has enrollment_status == 'enrolled'."""
    async with Client(mcp) as client:
        result = await client.call_tool("get_enrolled_courses", {})
    courses = json.loads(result.content[0].text)
    for course in courses:
        assert course["enrollment_status"] == "enrolled", (
            f"Expected enrolled, got {course['enrollment_status']} for {course['course_code']}"
        )


async def test_get_enrolled_courses_excludes_completed() -> None:
    """Completed courses (CS 250, CS 251) must not appear in the result."""
    async with Client(mcp) as client:
        result = await client.call_tool("get_enrolled_courses", {})
    courses = json.loads(result.content[0].text)
    codes = {c["course_code"] for c in courses}
    assert "CS 250" not in codes
    assert "CS 251" not in codes


async def test_get_enrolled_courses_contains_expected_courses() -> None:
    """The expected Spring 2025 courses appear in the result."""
    async with Client(mcp) as client:
        result = await client.call_tool("get_enrolled_courses", {})
    courses = json.loads(result.content[0].text)
    codes = {c["course_code"] for c in courses}
    assert "CS 243" in codes
    assert "CS 240" in codes
    assert "MA 261" in codes


async def test_get_enrolled_courses_record_structure() -> None:
    """Each enrolled course record has all required fields."""
    required = {
        "course_id",
        "course_code",
        "course_name",
        "semester",
        "credits",
        "enrollment_status",
    }
    async with Client(mcp) as client:
        result = await client.call_tool("get_enrolled_courses", {})
    courses = json.loads(result.content[0].text)
    for course in courses:
        assert required.issubset(course.keys()), f"Missing fields in course: {course}"
