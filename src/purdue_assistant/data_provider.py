"""Data provider for Purdue Assistant.

This module is the single point of contact between the MCP tools and the
underlying data source.  It reads from a local JSON fixture so we can build
and test tools without a live Brightspace connection.  When Brightspace
integration is ready, only this module changes; the MCP tool signatures stay
the same.

Data flow
---------
JSON file  →  _load_courses_file()  →  list[dict]
  →  _parse_courses()  →  list[Course]
  →  get_all_courses() / get_enrolled_courses() / …  →  caller
"""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import ValidationError

from purdue_assistant.models import Course, EnrollmentStatus

# Absolute path to the bundled fixture, resolved relative to this source file
# so the module works regardless of the current working directory.
_FIXTURES_DIR = Path(__file__).parent / "fixtures"
_SAMPLE_COURSES_FILE = _FIXTURES_DIR / "sample_courses.json"


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _load_courses_file(path: Path) -> list[dict]:  # type: ignore[type-arg]
    """Read and parse the courses JSON file into a list of raw dicts.

    Args:
        path: Path to the JSON file.

    Returns:
        A list of raw course dictionaries exactly as stored in the file.

    Raises:
        FileNotFoundError: If the JSON file does not exist.
        ValueError: If the file contains invalid JSON or is missing the
            top-level ``"courses"`` list.
    """
    if not path.exists():
        raise FileNotFoundError(
            f"Courses data file not found: {path}. "
            "Expected the bundled fixture at "
            "src/purdue_assistant/fixtures/sample_courses.json."
        )

    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Courses data file contains invalid JSON: {path}") from exc

    if "courses" not in raw or not isinstance(raw["courses"], list):
        raise ValueError(f"Courses data file is missing a top-level 'courses' list: {path}")

    return raw["courses"]  # type: ignore[return-value]


def _parse_courses(records: list[dict], source_path: Path) -> list[Course]:  # type: ignore[type-arg]
    """Validate and convert raw course dicts into ``Course`` objects.

    Invalid records are reported with the index and field that failed so the
    error is actionable.  This surfaces fixture mistakes immediately rather
    than letting bad data reach the MCP client.

    Args:
        records: Raw course dictionaries from the JSON file.
        source_path: The file path, included in the error message for context.

    Returns:
        A list of validated ``Course`` objects.

    Raises:
        ValueError: If any record fails Pydantic validation.
    """
    courses: list[Course] = []
    for i, record in enumerate(records):
        try:
            courses.append(Course.model_validate(record))
        except ValidationError as exc:
            raise ValueError(f"Invalid course record at index {i} in {source_path}: {exc}") from exc
    return courses


# ---------------------------------------------------------------------------
# Public provider functions
# ---------------------------------------------------------------------------


def get_all_courses(path: Path = _SAMPLE_COURSES_FILE) -> list[Course]:
    """Return every course record from the data source as validated objects.

    Args:
        path: Path to the JSON file.  Defaults to the bundled fixture.

    Returns:
        All course records as a list of :class:`~purdue_assistant.models.Course` objects.

    Raises:
        FileNotFoundError: If the data file does not exist.
        ValueError: If the file is malformed or any record fails validation.
    """
    records = _load_courses_file(path)
    return _parse_courses(records, path)


def get_enrolled_courses(path: Path = _SAMPLE_COURSES_FILE) -> list[Course]:
    """Return only courses whose enrollment status is ``"enrolled"``.

    Courses with any other status (``"completed"``, ``"dropped"``,
    ``"waitlisted"``) are excluded so the MCP tool surfaces only the user's
    active courses.

    Args:
        path: Path to the JSON file.  Defaults to the bundled fixture.

    Returns:
        A filtered list of :class:`~purdue_assistant.models.Course` objects.
    """
    return [c for c in get_all_courses(path) if c.enrollment_status == EnrollmentStatus.enrolled]


def get_course_details(course_id: str, path: Path = _SAMPLE_COURSES_FILE) -> Course:
    """Return a single course by its unique ID.

    The lookup uses an exact, case-sensitive match against ``course_id``.

    Args:
        course_id: The unique identifier to search for
            (e.g. ``"2025SP-CS24300"``).
        path: Path to the JSON file.  Defaults to the bundled fixture.

    Returns:
        The matching :class:`~purdue_assistant.models.Course`.

    Raises:
        ValueError: If no course with the given ID exists in the data source.
    """
    for course in get_all_courses(path):
        if course.course_id == course_id:
            return course
    raise ValueError(f"No course found with course_id '{course_id}'. Check the ID and try again.")


def get_courses_by_semester(semester: str, path: Path = _SAMPLE_COURSES_FILE) -> list[Course]:
    """Return all courses offered in a given semester.

    Matching is case-insensitive and ignores leading/trailing whitespace, so
    ``"spring 2025"``, ``"Spring 2025"``, and ``"  SPRING 2025  "`` all match
    the same records.

    Args:
        semester: The term to filter by (e.g. ``"Spring 2025"``).
        path: Path to the JSON file.  Defaults to the bundled fixture.

    Returns:
        A (possibly empty) list of :class:`~purdue_assistant.models.Course`
        objects for that semester.
    """
    target = semester.strip().casefold()
    return [c for c in get_all_courses(path) if c.semester.casefold() == target]
