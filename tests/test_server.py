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

_EXPECTED_TOOLS = {
    "get_server_status",
    "echo",
    "get_all_courses",
    "get_enrolled_courses",
    "get_course_details",
    "get_courses_by_semester",
}


async def test_server_exposes_six_tools() -> None:
    """The server must advertise exactly the six expected tools."""
    async with Client(mcp) as client:
        result = await client.list_tools()
        names = {t.name for t in result.tools}
    assert names == _EXPECTED_TOOLS


async def test_all_tool_names_are_registered() -> None:
    """Each expected tool name is present in the tool registry."""
    async with Client(mcp) as client:
        result = await client.list_tools()
        registered = {t.name for t in result.tools}
    for name in _EXPECTED_TOOLS:
        assert name in registered, f"Tool '{name}' is missing from the server"


# ---------------------------------------------------------------------------
# get_server_status
# ---------------------------------------------------------------------------


async def test_get_server_status_returns_json() -> None:
    """get_server_status returns a valid JSON string."""
    async with Client(mcp) as client:
        result = await client.call_tool("get_server_status", {})
    assert not result.is_error
    payload = json.loads(result.content[0].text)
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
    msg = "CS 243 — Artificial Intelligence Basics! 🎓"
    async with Client(mcp) as client:
        result = await client.call_tool("echo", {"message": msg})
    assert result.content[0].text == msg


# ---------------------------------------------------------------------------
# get_all_courses
# ---------------------------------------------------------------------------


async def test_get_all_courses_returns_json_list() -> None:
    """get_all_courses returns a valid JSON array."""
    async with Client(mcp) as client:
        result = await client.call_tool("get_all_courses", {})
    assert not result.is_error
    courses = json.loads(result.content[0].text)
    assert isinstance(courses, list)
    assert len(courses) > 0


async def test_get_all_courses_includes_completed() -> None:
    """get_all_courses includes courses with status 'completed'."""
    async with Client(mcp) as client:
        result = await client.call_tool("get_all_courses", {})
    courses = json.loads(result.content[0].text)
    statuses = {c["enrollment_status"] for c in courses}
    assert "completed" in statuses


async def test_get_all_courses_record_structure() -> None:
    """Every record from get_all_courses has all six required fields."""
    required = {
        "course_id",
        "course_code",
        "course_name",
        "semester",
        "credits",
        "enrollment_status",
    }
    async with Client(mcp) as client:
        result = await client.call_tool("get_all_courses", {})
    courses = json.loads(result.content[0].text)
    for course in courses:
        assert required.issubset(course.keys()), f"Missing fields in: {course}"


async def test_get_all_courses_count() -> None:
    """get_all_courses returns all five fixture courses."""
    async with Client(mcp) as client:
        result = await client.call_tool("get_all_courses", {})
    courses = json.loads(result.content[0].text)
    assert len(courses) == 5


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


# ---------------------------------------------------------------------------
# get_course_details
# ---------------------------------------------------------------------------


async def test_get_course_details_returns_json() -> None:
    """get_course_details returns a valid JSON object for a known ID."""
    async with Client(mcp) as client:
        result = await client.call_tool("get_course_details", {"course_id": "2025SP-CS24300"})
    assert not result.is_error
    course = json.loads(result.content[0].text)
    assert isinstance(course, dict)


async def test_get_course_details_correct_record() -> None:
    """The returned record matches the requested course ID."""
    async with Client(mcp) as client:
        result = await client.call_tool("get_course_details", {"course_id": "2025SP-CS24000"})
    course = json.loads(result.content[0].text)
    assert course["course_id"] == "2025SP-CS24000"
    assert course["course_code"] == "CS 240"
    assert course["course_name"] == "Programming in C"


async def test_get_course_details_nonexistent_id_returns_error_json() -> None:
    """An unknown course_id returns a JSON object containing an 'error' key."""
    async with Client(mcp) as client:
        result = await client.call_tool("get_course_details", {"course_id": "DOES-NOT-EXIST"})
    assert not result.is_error  # the tool itself does not raise; it returns an error payload
    payload = json.loads(result.content[0].text)
    assert "error" in payload


async def test_get_course_details_error_message_mentions_id() -> None:
    """The error payload for an unknown ID references the missing ID."""
    async with Client(mcp) as client:
        result = await client.call_tool("get_course_details", {"course_id": "MISSING-ID"})
    payload = json.loads(result.content[0].text)
    assert "MISSING-ID" in payload["error"]


# ---------------------------------------------------------------------------
# get_courses_by_semester
# ---------------------------------------------------------------------------


async def test_get_courses_by_semester_returns_json_list() -> None:
    """get_courses_by_semester returns a valid JSON array."""
    async with Client(mcp) as client:
        result = await client.call_tool("get_courses_by_semester", {"semester": "Spring 2025"})
    assert not result.is_error
    courses = json.loads(result.content[0].text)
    assert isinstance(courses, list)


async def test_get_courses_by_semester_spring_2025() -> None:
    """Spring 2025 returns CS 243, CS 240, and MA 261."""
    async with Client(mcp) as client:
        result = await client.call_tool("get_courses_by_semester", {"semester": "Spring 2025"})
    courses = json.loads(result.content[0].text)
    codes = {c["course_code"] for c in courses}
    assert "CS 243" in codes
    assert "CS 240" in codes
    assert "MA 261" in codes


async def test_get_courses_by_semester_fall_2024() -> None:
    """Fall 2024 returns CS 250 and CS 251."""
    async with Client(mcp) as client:
        result = await client.call_tool("get_courses_by_semester", {"semester": "Fall 2024"})
    courses = json.loads(result.content[0].text)
    codes = {c["course_code"] for c in courses}
    assert "CS 250" in codes
    assert "CS 251" in codes


async def test_get_courses_by_semester_case_insensitive() -> None:
    """Semester matching is case-insensitive via the MCP tool."""
    async with Client(mcp) as client:
        r1 = await client.call_tool("get_courses_by_semester", {"semester": "spring 2025"})
        r2 = await client.call_tool("get_courses_by_semester", {"semester": "SPRING 2025"})
    ids1 = {c["course_id"] for c in json.loads(r1.content[0].text)}
    ids2 = {c["course_id"] for c in json.loads(r2.content[0].text)}
    assert ids1 == ids2


async def test_get_courses_by_semester_unknown_returns_empty_list() -> None:
    """An unknown semester returns an empty JSON array, not an error."""
    async with Client(mcp) as client:
        result = await client.call_tool("get_courses_by_semester", {"semester": "Summer 1999"})
    courses = json.loads(result.content[0].text)
    assert courses == []
