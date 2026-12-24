"""Tests for purdue_assistant.data_provider.

All tests use in-process calls and do not require network access.
Courses used here are fictional and do not represent real academic records.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from purdue_assistant import data_provider

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _write_courses(tmp_path: Path, courses: list) -> Path:
    """Write a minimal courses JSON file to a temp directory."""
    p = tmp_path / "courses.json"
    p.write_text(json.dumps({"courses": courses}), encoding="utf-8")
    return p


# ---------------------------------------------------------------------------
# Loading the sample fixture
# ---------------------------------------------------------------------------


def test_get_all_courses_returns_list() -> None:
    """The bundled fixture loads without error and returns a non-empty list."""
    courses = data_provider.get_all_courses()
    assert isinstance(courses, list)
    assert len(courses) > 0


def test_get_all_courses_contain_expected_fields() -> None:
    """Every course record has the required fields."""
    required = {
        "course_id",
        "course_code",
        "course_name",
        "semester",
        "credits",
        "enrollment_status",
    }
    for course in data_provider.get_all_courses():
        assert required.issubset(course.keys()), f"Missing fields in: {course}"


def test_fixture_contains_known_courses() -> None:
    """The fixture includes the expected Purdue CS courses."""
    codes = {c["course_code"] for c in data_provider.get_all_courses()}
    assert "CS 250" in codes
    assert "CS 251" in codes
    assert "CS 243" in codes
    assert "CS 240" in codes


# ---------------------------------------------------------------------------
# Filtering enrolled courses
# ---------------------------------------------------------------------------


def test_get_enrolled_courses_excludes_completed(tmp_path: Path) -> None:
    """Completed courses must not appear in the enrolled result."""
    courses = [
        {
            "course_id": "A",
            "course_code": "CS 101",
            "course_name": "Intro",
            "semester": "Fall 2024",
            "credits": 3,
            "enrollment_status": "completed",
        },
        {
            "course_id": "B",
            "course_code": "CS 201",
            "course_name": "Data",
            "semester": "Spring 2025",
            "credits": 3,
            "enrollment_status": "enrolled",
        },
    ]
    path = _write_courses(tmp_path, courses)
    result = data_provider.get_enrolled_courses(path)
    assert len(result) == 1
    assert result[0]["course_code"] == "CS 201"


def test_get_enrolled_courses_returns_only_enrolled(tmp_path: Path) -> None:
    """Only courses with status 'enrolled' are returned."""
    courses = [
        {
            "course_id": "X",
            "course_code": "CS 300",
            "course_name": "X",
            "semester": "Spring 2025",
            "credits": 3,
            "enrollment_status": "enrolled",
        },
        {
            "course_id": "Y",
            "course_code": "CS 301",
            "course_name": "Y",
            "semester": "Spring 2025",
            "credits": 3,
            "enrollment_status": "dropped",
        },
        {
            "course_id": "Z",
            "course_code": "CS 302",
            "course_name": "Z",
            "semester": "Fall 2025",
            "credits": 3,
            "enrollment_status": "waitlisted",
        },
    ]
    path = _write_courses(tmp_path, courses)
    result = data_provider.get_enrolled_courses(path)
    assert all(c["enrollment_status"] == "enrolled" for c in result)
    assert len(result) == 1


def test_get_enrolled_courses_empty_when_none_enrolled(tmp_path: Path) -> None:
    """Returns an empty list when no courses are currently enrolled."""
    courses = [
        {
            "course_id": "A",
            "course_code": "CS 101",
            "course_name": "Intro",
            "semester": "Fall 2024",
            "credits": 3,
            "enrollment_status": "completed",
        },
    ]
    path = _write_courses(tmp_path, courses)
    result = data_provider.get_enrolled_courses(path)
    assert result == []


def test_bundled_fixture_has_enrolled_and_completed() -> None:
    """The bundled sample_courses.json includes both enrolled and completed courses."""
    all_courses = data_provider.get_all_courses()
    statuses = {c["enrollment_status"] for c in all_courses}
    assert "enrolled" in statuses
    assert "completed" in statuses


def test_bundled_enrolled_courses_are_subset_of_all() -> None:
    """get_enrolled_courses() returns a strict subset of get_all_courses()."""
    enrolled = data_provider.get_enrolled_courses()
    all_courses = data_provider.get_all_courses()
    enrolled_ids = {c["course_id"] for c in enrolled}
    all_ids = {c["course_id"] for c in all_courses}
    assert enrolled_ids.issubset(all_ids)
    assert len(enrolled) < len(all_courses)


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------


def test_missing_file_raises_file_not_found(tmp_path: Path) -> None:
    """FileNotFoundError is raised when the data file does not exist."""
    missing = tmp_path / "nonexistent.json"
    with pytest.raises(FileNotFoundError, match="Courses data file not found"):
        data_provider.get_enrolled_courses(missing)


def test_invalid_json_raises_value_error(tmp_path: Path) -> None:
    """ValueError is raised when the file contains malformed JSON."""
    bad = tmp_path / "bad.json"
    bad.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(ValueError, match="invalid JSON"):
        data_provider.get_enrolled_courses(bad)


def test_missing_courses_key_raises_value_error(tmp_path: Path) -> None:
    """ValueError is raised when the JSON file lacks the 'courses' list."""
    wrong = tmp_path / "wrong.json"
    wrong.write_text(json.dumps({"data": []}), encoding="utf-8")
    with pytest.raises(ValueError, match="missing a top-level 'courses' list"):
        data_provider.get_enrolled_courses(wrong)
