"""Tests for purdue_assistant.data_provider.

All tests use in-process calls and do not require network access.
Courses used here are fictional and do not represent real academic records.

The data provider now returns validated Course objects instead of raw dicts.
Tests that previously accessed dict keys (e.g. c["course_code"]) now access
Pydantic model attributes (e.g. c.course_code).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from purdue_assistant import data_provider
from purdue_assistant.models import Course, EnrollmentStatus

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _write_courses(tmp_path: Path, courses: list) -> Path:  # type: ignore[type-arg]
    """Write a minimal courses JSON file to a temp directory."""
    p = tmp_path / "courses.json"
    p.write_text(json.dumps({"courses": courses}), encoding="utf-8")
    return p


def _make_course_dict(
    course_id: str = "X",
    course_code: str = "CS 100",
    course_name: str = "Test Course",
    semester: str = "Spring 2025",
    credits: int = 3,
    enrollment_status: str = "enrolled",
) -> dict:  # type: ignore[type-arg]
    """Return a minimal valid course dictionary."""
    return {
        "course_id": course_id,
        "course_code": course_code,
        "course_name": course_name,
        "semester": semester,
        "credits": credits,
        "enrollment_status": enrollment_status,
    }


# ---------------------------------------------------------------------------
# Loading the sample fixture
# ---------------------------------------------------------------------------


def test_get_all_courses_returns_list_of_courses() -> None:
    """The bundled fixture loads without error and returns Course objects."""
    courses = data_provider.get_all_courses()
    assert isinstance(courses, list)
    assert len(courses) > 0
    assert all(isinstance(c, Course) for c in courses)


def test_get_all_courses_contain_expected_fields() -> None:
    """Every Course object has the required attributes populated."""
    for course in data_provider.get_all_courses():
        assert course.course_id
        assert course.course_code
        assert course.course_name
        assert course.semester
        assert course.credits >= 0
        assert isinstance(course.enrollment_status, EnrollmentStatus)


def test_fixture_contains_known_courses() -> None:
    """The fixture includes the expected Purdue CS courses."""
    codes = {c.course_code for c in data_provider.get_all_courses()}
    assert "CS 250" in codes
    assert "CS 251" in codes
    assert "CS 243" in codes
    assert "CS 240" in codes


def test_fixture_cs243_has_corrected_title() -> None:
    """CS 243 (course number 24300) is titled 'Artificial Intelligence Basics'."""
    courses = {c.course_code: c for c in data_provider.get_all_courses()}
    assert courses["CS 243"].course_name == "Artificial Intelligence Basics"


# ---------------------------------------------------------------------------
# get_enrolled_courses
# ---------------------------------------------------------------------------


def test_get_enrolled_courses_returns_course_objects() -> None:
    """get_enrolled_courses() returns a list of Course objects."""
    courses = data_provider.get_enrolled_courses()
    assert all(isinstance(c, Course) for c in courses)


def test_get_enrolled_courses_excludes_completed(tmp_path: Path) -> None:
    """Completed courses must not appear in the enrolled result."""
    records = [
        _make_course_dict(course_id="A", course_code="CS 101", enrollment_status="completed"),
        _make_course_dict(course_id="B", course_code="CS 201", enrollment_status="enrolled"),
    ]
    path = _write_courses(tmp_path, records)
    result = data_provider.get_enrolled_courses(path)
    assert len(result) == 1
    assert result[0].course_code == "CS 201"


def test_get_enrolled_courses_returns_only_enrolled(tmp_path: Path) -> None:
    """Only courses with status 'enrolled' are returned."""
    records = [
        _make_course_dict(course_id="X", enrollment_status="enrolled"),
        _make_course_dict(course_id="Y", enrollment_status="dropped"),
        _make_course_dict(course_id="Z", enrollment_status="waitlisted"),
    ]
    path = _write_courses(tmp_path, records)
    result = data_provider.get_enrolled_courses(path)
    assert all(c.enrollment_status == EnrollmentStatus.enrolled for c in result)
    assert len(result) == 1


def test_get_enrolled_courses_empty_when_none_enrolled(tmp_path: Path) -> None:
    """Returns an empty list when no courses are currently enrolled."""
    records = [_make_course_dict(enrollment_status="completed")]
    path = _write_courses(tmp_path, records)
    assert data_provider.get_enrolled_courses(path) == []


def test_bundled_fixture_has_enrolled_and_completed() -> None:
    """The bundled fixture includes both enrolled and completed courses."""
    statuses = {c.enrollment_status for c in data_provider.get_all_courses()}
    assert EnrollmentStatus.enrolled in statuses
    assert EnrollmentStatus.completed in statuses


def test_bundled_enrolled_courses_are_subset_of_all() -> None:
    """get_enrolled_courses() returns a strict subset of get_all_courses()."""
    enrolled_ids = {c.course_id for c in data_provider.get_enrolled_courses()}
    all_ids = {c.course_id for c in data_provider.get_all_courses()}
    assert enrolled_ids.issubset(all_ids)
    assert len(enrolled_ids) < len(all_ids)


# ---------------------------------------------------------------------------
# get_course_details
# ---------------------------------------------------------------------------


def test_get_course_details_returns_course_object() -> None:
    """get_course_details() returns a single Course object."""
    course = data_provider.get_course_details("2025SP-CS24300")
    assert isinstance(course, Course)


def test_get_course_details_correct_course() -> None:
    """The returned course matches the requested ID."""
    course = data_provider.get_course_details("2025SP-CS24300")
    assert course.course_id == "2025SP-CS24300"
    assert course.course_code == "CS 243"


def test_get_course_details_each_fixture_id() -> None:
    """Every course ID in the fixture can be retrieved individually."""
    all_courses = data_provider.get_all_courses()
    for expected in all_courses:
        found = data_provider.get_course_details(expected.course_id)
        assert found.course_id == expected.course_id


def test_get_course_details_nonexistent_id_raises() -> None:
    """ValueError is raised for a course_id that does not exist."""
    with pytest.raises(ValueError, match="No course found with course_id"):
        data_provider.get_course_details("DOES-NOT-EXIST")


def test_get_course_details_id_is_case_sensitive(tmp_path: Path) -> None:
    """course_id matching is case-sensitive."""
    records = [_make_course_dict(course_id="2025SP-CS24300")]
    path = _write_courses(tmp_path, records)
    with pytest.raises(ValueError):
        data_provider.get_course_details("2025sp-cs24300", path)


# ---------------------------------------------------------------------------
# get_courses_by_semester
# ---------------------------------------------------------------------------


def test_get_courses_by_semester_returns_course_objects() -> None:
    """get_courses_by_semester() returns a list of Course objects."""
    courses = data_provider.get_courses_by_semester("Spring 2025")
    assert all(isinstance(c, Course) for c in courses)


def test_get_courses_by_semester_exact_match() -> None:
    """Returns courses for the exact semester string."""
    courses = data_provider.get_courses_by_semester("Spring 2025")
    assert len(courses) > 0
    assert all(c.semester == "Spring 2025" for c in courses)


def test_get_courses_by_semester_case_insensitive() -> None:
    """Semester matching ignores case."""
    lower = data_provider.get_courses_by_semester("spring 2025")
    upper = data_provider.get_courses_by_semester("SPRING 2025")
    mixed = data_provider.get_courses_by_semester("Spring 2025")
    assert {c.course_id for c in lower} == {c.course_id for c in upper}
    assert {c.course_id for c in lower} == {c.course_id for c in mixed}


def test_get_courses_by_semester_whitespace_tolerant() -> None:
    """Surrounding whitespace in the semester argument is ignored."""
    normal = data_provider.get_courses_by_semester("Fall 2024")
    padded = data_provider.get_courses_by_semester("  Fall 2024  ")
    assert {c.course_id for c in normal} == {c.course_id for c in padded}


def test_get_courses_by_semester_unknown_returns_empty() -> None:
    """An unrecognised semester returns an empty list, not an error."""
    result = data_provider.get_courses_by_semester("Summer 1999")
    assert result == []


def test_get_courses_by_semester_fall_2024() -> None:
    """Fall 2024 returns CS 250 and CS 251."""
    courses = data_provider.get_courses_by_semester("Fall 2024")
    codes = {c.course_code for c in courses}
    assert "CS 250" in codes
    assert "CS 251" in codes


def test_get_courses_by_semester_spring_2025() -> None:
    """Spring 2025 returns CS 243, CS 240, and MA 261."""
    courses = data_provider.get_courses_by_semester("Spring 2025")
    codes = {c.course_code for c in courses}
    assert "CS 243" in codes
    assert "CS 240" in codes
    assert "MA 261" in codes


def test_get_courses_by_semester_excludes_other_semesters(tmp_path: Path) -> None:
    """Only courses from the requested semester are returned."""
    records = [
        _make_course_dict(course_id="A", semester="Fall 2024"),
        _make_course_dict(course_id="B", semester="Spring 2025"),
        _make_course_dict(course_id="C", semester="Spring 2025"),
    ]
    path = _write_courses(tmp_path, records)
    result = data_provider.get_courses_by_semester("Spring 2025", path)
    ids = {c.course_id for c in result}
    assert ids == {"B", "C"}
    assert "A" not in ids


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


def test_invalid_course_record_raises_value_error(tmp_path: Path) -> None:
    """ValueError is raised when a course record fails Pydantic validation."""
    records = [
        _make_course_dict(credits=-5),  # negative credits are invalid
    ]
    path = _write_courses(tmp_path, records)
    with pytest.raises(ValueError, match="Invalid course record"):
        data_provider.get_all_courses(path)


def test_invalid_status_in_record_raises_value_error(tmp_path: Path) -> None:
    """ValueError is raised when a record has an unrecognised enrollment_status."""
    records = [
        _make_course_dict(enrollment_status="in_progress"),
    ]
    path = _write_courses(tmp_path, records)
    with pytest.raises(ValueError, match="Invalid course record"):
        data_provider.get_all_courses(path)
