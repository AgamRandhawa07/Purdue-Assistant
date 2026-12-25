"""Purdue Assistant MCP server.

This module defines the MCP server and registers all academic tools that AI
clients (such as ChatGPT) can discover and call over the Model Context
Protocol.

How tool registration works
---------------------------
``MCPServer`` maintains an internal registry of tools.  Applying the
``@mcp.tool()`` decorator to a function reads its name, type annotations, and
docstring, then registers a ``Tool`` entry the SDK sends to clients during the
``initialize`` / ``tools/list`` handshake.  When a client calls a tool, the
SDK routes the JSON-RPC request to the matching function, validates the
arguments against the inferred JSON schema, and returns the result wrapped in
a ``CallToolResult``.

How stdio transport works
-------------------------
``mcp.run(transport="stdio")`` reads JSON-RPC messages from stdin and writes
responses to stdout.  The process keeps running until the client closes the
connection.  No network port is opened.  This is the standard transport used
by Claude Desktop, ChatGPT Desktop, and MCP Inspector.

How academic data flows to the client
--------------------------------------
AI client  →  JSON-RPC tools/call
  →  tool function (this module)
  →  data_provider function
  →  reads fixtures/sample_courses.json
  →  parses and validates into Course objects
  →  filters / looks up as requested
  →  .model_dump() serialises back to plain dicts
  →  json.dumps() produces the tool's text result
  →  SDK wraps in TextContent / CallToolResult
  →  AI client receives and interprets the data

Pydantic serialisation at the MCP boundary
-------------------------------------------
MCP tools return plain strings.  ``Course.model_dump()`` converts a validated
Pydantic object back into a plain dict (preserving the original field names
and enum string values), and ``json.dumps()`` then produces the JSON string
the tool returns.  This keeps serialisation explicit and in one place.

Importing this module does not start the server.  Call ``main()`` or run the
module directly (``python -m purdue_assistant.server``) to start it.
"""

from __future__ import annotations

import json

from mcp.server.mcpserver import MCPServer

from purdue_assistant import __version__, data_provider

mcp = MCPServer("Purdue Assistant")


# ---------------------------------------------------------------------------
# Utility
# ---------------------------------------------------------------------------


def _serialise_courses(courses: list) -> str:  # type: ignore[type-arg]
    """Convert a list of Course objects to a JSON string.

    Uses Pydantic's ``model_dump()`` so enum values are serialised as their
    string representations (e.g. ``"enrolled"`` rather than the enum member).
    """
    return json.dumps([c.model_dump() for c in courses])


# ---------------------------------------------------------------------------
# Utility / diagnostic tools
# ---------------------------------------------------------------------------


@mcp.tool()
def get_server_status() -> str:
    """Return the application name, version, and running status.

    Use this tool to verify that the Purdue Assistant MCP server is reachable
    and to discover which version is running.

    Returns:
        A JSON string containing ``name``, ``version``, and ``status``.
    """
    payload = {
        "name": "Purdue Assistant",
        "version": __version__,
        "status": "running",
    }
    return json.dumps(payload)


@mcp.tool()
def echo(message: str) -> str:
    """Return the supplied message unchanged.

    Use this tool to verify that MCP parameter passing and round-trip
    communication are working correctly.

    Args:
        message: Any string.  It will be returned as-is.

    Returns:
        The same string that was passed in.
    """
    return message


# ---------------------------------------------------------------------------
# Academic data tools — sample data only, not connected to Brightspace
# ---------------------------------------------------------------------------


@mcp.tool()
def get_all_courses() -> str:
    """Retrieve every course record from the academic data source.

    Returns all courses regardless of enrollment status or semester.

    Each course record includes:
    - ``course_id``          — unique identifier (e.g. ``"2025SP-CS24300"``)
    - ``course_code``        — department and number (e.g. ``"CS 243"``)
    - ``course_name``        — full title
    - ``semester``           — term (e.g. ``"Spring 2025"``)
    - ``credits``            — credit hours
    - ``enrollment_status``  — ``"enrolled"``, ``"completed"``, ``"dropped"``,
      or ``"waitlisted"``

    **Note:** This tool reads from a local sample fixture containing fictional
    academic records.  It does not connect to Brightspace.

    Returns:
        A JSON string containing a list of all course records.
    """
    courses = data_provider.get_all_courses()
    return _serialise_courses(courses)


@mcp.tool()
def get_enrolled_courses() -> str:
    """Retrieve currently enrolled courses from the academic data source.

    Returns courses whose enrollment status is ``"enrolled"``.  Completed,
    dropped, waitlisted, and future courses are excluded.

    Each course record includes:
    - ``course_id``          — unique identifier
    - ``course_code``        — department and number (e.g. ``"CS 243"``)
    - ``course_name``        — full title
    - ``semester``           — term (e.g. ``"Spring 2025"``)
    - ``credits``            — credit hours
    - ``enrollment_status``  — always ``"enrolled"`` in this result

    **Note:** This tool reads from a local sample fixture containing fictional
    academic records.  It does not connect to Brightspace.

    Returns:
        A JSON string containing a list of enrolled course records.
    """
    courses = data_provider.get_enrolled_courses()
    return _serialise_courses(courses)


@mcp.tool()
def get_course_details(course_id: str) -> str:
    """Retrieve details for a single course by its unique ID.

    Args:
        course_id: The exact unique identifier of the course
            (e.g. ``"2025SP-CS24300"``).  IDs are case-sensitive.

    **Note:** This tool reads from a local sample fixture containing fictional
    academic records.  It does not connect to Brightspace.

    Returns:
        A JSON string containing the course record, or an error message if
        the ID is not found.
    """
    try:
        course = data_provider.get_course_details(course_id)
        return json.dumps(course.model_dump())
    except ValueError as exc:
        return json.dumps({"error": str(exc)})


@mcp.tool()
def get_courses_by_semester(semester: str) -> str:
    """Retrieve all courses offered in a given semester.

    Matching is case-insensitive and ignores surrounding whitespace, so
    ``"spring 2025"`` and ``"Spring 2025"`` return the same results.

    Args:
        semester: The term to filter by (e.g. ``"Spring 2025"``).

    **Note:** This tool reads from a local sample fixture containing fictional
    academic records.  It does not connect to Brightspace.

    Returns:
        A JSON string containing a (possibly empty) list of course records
        for that semester.
    """
    courses = data_provider.get_courses_by_semester(semester)
    return _serialise_courses(courses)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main() -> None:
    """Start the Purdue Assistant MCP server using stdio transport."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
