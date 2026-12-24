"""Purdue Assistant MCP server.

This module defines the FastMCP server and registers the academic tools that
AI clients (such as ChatGPT) can discover and call over the Model Context
Protocol.

How tool registration works
---------------------------
``MCPServer`` (the successor to ``FastMCP`` in MCP Python SDK v2) maintains an
internal registry of tools.  Applying the ``@mcp.tool()`` decorator to a
function reads the function's name, type annotations, and docstring, then
registers a ``Tool`` entry that the SDK sends to the client during the
``initialize`` / ``tools/list`` handshake.  When the client calls a tool, the
SDK routes the JSON-RPC request to the matching function, validates the
arguments against the inferred JSON schema, and returns the result as a
``CallToolResult``.

How stdio transport works
-------------------------
Running ``mcp.run(transport="stdio")`` tells the SDK to read JSON-RPC messages
from stdin and write responses to stdout.  The process keeps running until the
client closes the connection.  This is the standard transport used by Claude
Desktop, ChatGPT Desktop, and the MCP Inspector.  No network port is opened.

How academic data flows to the client
--------------------------------------
AI client  →  JSON-RPC call_tool  →  ``get_enrolled_courses()`` (server.py)
  →  ``data_provider.get_enrolled_courses()``
  →  reads ``fixtures/sample_courses.json``
  →  filters to enrollment_status == "enrolled"
  →  returns list[dict]
  →  SDK serialises as TextContent JSON in the CallToolResult
  →  AI client receives and interprets the data

Importing this module does not start the server.  Call ``main()`` or run the
module directly (``python -m purdue_assistant.server``) to start it.
"""

from __future__ import annotations

import json

from mcp.server.mcpserver import MCPServer

from purdue_assistant import __version__, data_provider

mcp = MCPServer("Purdue Assistant")


# ---------------------------------------------------------------------------
# Tools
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


@mcp.tool()
def get_enrolled_courses() -> str:
    """Retrieve currently enrolled courses from the academic data source.

    Returns courses whose enrollment status is ``"enrolled"``.  Completed,
    dropped, or future courses are excluded.

    Each course record includes:
    - ``course_id``    — unique identifier
    - ``course_code``  — department and number (e.g. ``"CS 243"``)
    - ``course_name``  — full title
    - ``semester``     — term (e.g. ``"Spring 2025"``)
    - ``credits``      — credit hours
    - ``enrollment_status`` — always ``"enrolled"`` in this result

    **Note:** This tool currently reads from a local sample fixture.  It does
    not connect to Brightspace.

    Returns:
        A JSON string containing a list of enrolled course records.
    """
    courses = data_provider.get_enrolled_courses()
    return json.dumps(courses)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main() -> None:
    """Start the Purdue Assistant MCP server using stdio transport."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
