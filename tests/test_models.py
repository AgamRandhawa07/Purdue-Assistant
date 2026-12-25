"""Tests for purdue_assistant.models.

Verifies that the Course model and EnrollmentStatus enum validate, reject, and
serialise data correctly.  All course data used here is fictional.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from purdue_assistant.models import Course, EnrollmentStatus

# ---------------------------------------------------------------------------
# EnrollmentStatus enum
# ---------------------------------------------------------------------------


def test_enrollment_status_values() -> None:
    """The enum has exactly the four expected string values."""
    expected = {"enrolled", "completed", "dropped", "waitlisted"}
    actual = {s.value for s in EnrollmentStatus}
    assert actual == expected


def test_enrollment_status_is_str_subclass() -> None:
    """EnrollmentStatus values compare equal to plain strings."""
    assert EnrollmentStatus.enrolled == "enrolled"
    assert EnrollmentStatus.completed == "completed"
    assert EnrollmentStatus.dropped == "dropped"
    assert EnrollmentStatus.waitlisted == "waitlisted"


# ---------------------------------------------------------------------------
# Valid Course creation
# ---------------------------------------------------------------------------


def test_valid_course_construction() -> None:
    """A complete, valid course dict is accepted without error."""
    course = Course(
        course_id="2025SP-CS24300",
        course_code="CS 243",
        course_name="Artificial Intelligence Basics",
        semester="Spring 2025",
        credits=3,
        enrollment_status="enrolled",
    )
    assert course.course_id == "2025SP-CS24300"
    assert course.course_code == "CS 243"
    assert course.course_name == "Artificial Intelligence Basics"
    assert course.semester == "Spring 2025"
    assert course.credits == 3
    assert course.enrollment_status == EnrollmentStatus.enrolled


def test_valid_course_all_statuses() -> None:
    """A course can be created with each of the four valid statuses."""
    base = dict(
        course_id="X",
        course_code="CS 100",
        course_name="Test",
        semester="Fall 2025",
        credits=3,
    )
    for status in ("enrolled", "completed", "dropped", "waitlisted"):
        course = Course(**base, enrollment_status=status)
        assert course.enrollment_status.value == status


def test_valid_course_zero_credits() -> None:
    """Zero credits is a valid value (some seminars carry 0 credits)."""
    course = Course(
        course_id="X",
        course_code="CS 100",
        course_name="Seminar",
        semester="Fall 2025",
        credits=0,
        enrollment_status="enrolled",
    )
    assert course.credits == 0


def test_model_validate_from_dict() -> None:
    """Course.model_validate() accepts a plain dictionary."""
    data = {
        "course_id": "2025SP-CS24000",
        "course_code": "CS 240",
        "course_name": "Programming in C",
        "semester": "Spring 2025",
        "credits": 3,
        "enrollment_status": "enrolled",
    }
    course = Course.model_validate(data)
    assert course.course_code == "CS 240"


# ---------------------------------------------------------------------------
# Validation: missing required fields
# ---------------------------------------------------------------------------


def test_missing_course_id_raises() -> None:
    """ValidationError is raised when course_id is absent."""
    with pytest.raises(ValidationError, match="course_id"):
        Course(
            course_code="CS 100",
            course_name="Test",
            semester="Fall 2025",
            credits=3,
            enrollment_status="enrolled",
        )


def test_missing_credits_raises() -> None:
    """ValidationError is raised when credits is absent."""
    with pytest.raises(ValidationError, match="credits"):
        Course(
            course_id="X",
            course_code="CS 100",
            course_name="Test",
            semester="Fall 2025",
            enrollment_status="enrolled",
        )


def test_missing_enrollment_status_raises() -> None:
    """ValidationError is raised when enrollment_status is absent."""
    with pytest.raises(ValidationError, match="enrollment_status"):
        Course(
            course_id="X",
            course_code="CS 100",
            course_name="Test",
            semester="Fall 2025",
            credits=3,
        )


# ---------------------------------------------------------------------------
# Validation: empty strings
# ---------------------------------------------------------------------------


def test_empty_course_id_raises() -> None:
    """ValidationError is raised when course_id is an empty string."""
    with pytest.raises(ValidationError, match="course_id"):
        Course(
            course_id="",
            course_code="CS 100",
            course_name="Test",
            semester="Fall 2025",
            credits=3,
            enrollment_status="enrolled",
        )


def test_whitespace_only_course_name_raises() -> None:
    """A string of only whitespace is stripped to empty and rejected."""
    with pytest.raises(ValidationError, match="course_name"):
        Course(
            course_id="X",
            course_code="CS 100",
            course_name="   ",
            semester="Fall 2025",
            credits=3,
            enrollment_status="enrolled",
        )


def test_whitespace_stripped_from_string_fields() -> None:
    """Leading and trailing whitespace is stripped from string fields."""
    course = Course(
        course_id="  2025SP-CS24000  ",
        course_code="  CS 240  ",
        course_name="  Programming in C  ",
        semester="  Spring 2025  ",
        credits=3,
        enrollment_status="enrolled",
    )
    assert course.course_id == "2025SP-CS24000"
    assert course.course_code == "CS 240"
    assert course.course_name == "Programming in C"
    assert course.semester == "Spring 2025"


# ---------------------------------------------------------------------------
# Validation: invalid values
# ---------------------------------------------------------------------------


def test_negative_credits_raises() -> None:
    """ValidationError is raised when credits is negative."""
    with pytest.raises(ValidationError, match="credits"):
        Course(
            course_id="X",
            course_code="CS 100",
            course_name="Test",
            semester="Fall 2025",
            credits=-1,
            enrollment_status="enrolled",
        )


def test_invalid_enrollment_status_raises() -> None:
    """ValidationError is raised for an unrecognised enrollment status."""
    with pytest.raises(ValidationError, match="enrollment_status"):
        Course(
            course_id="X",
            course_code="CS 100",
            course_name="Test",
            semester="Fall 2025",
            credits=3,
            enrollment_status="in_progress",
        )


def test_string_credits_rejected() -> None:
    """A non-integer value for credits raises ValidationError."""
    with pytest.raises(ValidationError):
        Course(
            course_id="X",
            course_code="CS 100",
            course_name="Test",
            semester="Fall 2025",
            credits="three",  # type: ignore[arg-type]
            enrollment_status="enrolled",
        )


# ---------------------------------------------------------------------------
# Serialisation
# ---------------------------------------------------------------------------


def test_model_dump_produces_dict() -> None:
    """model_dump() returns a plain dict with correct field names and values."""
    course = Course(
        course_id="2025SP-CS24000",
        course_code="CS 240",
        course_name="Programming in C",
        semester="Spring 2025",
        credits=3,
        enrollment_status="enrolled",
    )
    d = course.model_dump()
    assert isinstance(d, dict)
    assert d["course_id"] == "2025SP-CS24000"
    assert d["credits"] == 3
    # Enum serialises to its string value
    assert d["enrollment_status"] == EnrollmentStatus.enrolled


def test_model_dump_enum_as_string() -> None:
    """model_dump(mode='json') serialises the enum as a plain string."""
    course = Course(
        course_id="X",
        course_code="CS 100",
        course_name="Test",
        semester="Fall 2025",
        credits=3,
        enrollment_status="completed",
    )
    d = course.model_dump(mode="json")
    assert d["enrollment_status"] == "completed"
    assert isinstance(d["enrollment_status"], str)


def test_model_dump_contains_all_fields() -> None:
    """model_dump() output contains exactly the six expected fields."""
    course = Course(
        course_id="X",
        course_code="CS 100",
        course_name="Test",
        semester="Fall 2025",
        credits=3,
        enrollment_status="enrolled",
    )
    keys = set(course.model_dump().keys())
    assert keys == {
        "course_id",
        "course_code",
        "course_name",
        "semester",
        "credits",
        "enrollment_status",
    }
