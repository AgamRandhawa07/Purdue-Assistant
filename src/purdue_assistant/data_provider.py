"""Data provider for Purdue Assistant.

This module is the single point of contact between the MCP tools and the
underlying data source.  Right now it reads from a local JSON fixture so we
can build and test the tools without a live Brightspace connection.  In a
later phase the functions here will be swapped out to call the Brightspace
API; the MCP tool signatures will not need to change.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

# Absolute path to the bundled fixture file, resolved relative to this source
# file so the module works regardless of the current working directory.
_FIXTURES_DIR = Path(__file__).parent / "fixtures"
_SAMPLE_COURSES_FILE = _FIXTURES_DIR / "sample_courses.json"


def _load_courses_file(path: Path = _SAMPLE_COURSES_FILE) -> list[dict[str, Any]]:
    """Read and parse the courses JSON file.

    Args:
        path: Path to the JSON file.  Defaults to the bundled fixture.

    Returns:
        A list of raw course dictionaries exactly as stored in the file.

    Raises:
        FileNotFoundError: If the JSON file does not exist at *path*.
        ValueError: If the file contains invalid JSON or is missing the
            top-level ``"courses"`` key.
    """
    if not path.exists():
        raise FileNotFoundError(
            f"Courses data file not found: {path}. "
            "Expected the bundled fixture at src/purdue_assistant/fixtures/sample_courses.json."
        )

    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Courses data file contains invalid JSON: {path}") from exc

    if "courses" not in raw or not isinstance(raw["courses"], list):
        raise ValueError(f"Courses data file is missing a top-level 'courses' list: {path}")

    return raw["courses"]  # type: ignore[return-value]


def get_all_courses(path: Path = _SAMPLE_COURSES_FILE) -> list[dict[str, Any]]:
    """Return every course record from the data source.

    Args:
        path: Path to the JSON file.  Defaults to the bundled fixture.

    Returns:
        All course records as a list of dictionaries.
    """
    return _load_courses_file(path)


def get_enrolled_courses(path: Path = _SAMPLE_COURSES_FILE) -> list[dict[str, Any]]:
    """Return only courses whose enrollment status is ``"enrolled"``.

    Courses with any other status (e.g. ``"completed"``, ``"dropped"``) are
    excluded so the MCP tool surfaces only the user's current semester.

    Args:
        path: Path to the JSON file.  Defaults to the bundled fixture.

    Returns:
        A filtered list of course records.
    """
    all_courses = _load_courses_file(path)
    return [c for c in all_courses if c.get("enrollment_status") == "enrolled"]
