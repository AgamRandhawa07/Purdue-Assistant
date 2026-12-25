"""Pydantic data models for Purdue Assistant.

Why Pydantic instead of plain dictionaries
-------------------------------------------
Raw JSON is untyped: a dictionary gives you no guarantees about which keys are
present, what types the values have, or whether the data makes sense (e.g. a
course with negative credits).  Pydantic models solve this at the boundary
where data enters the application:

1. **Validation on construction** — Pydantic raises a ``ValidationError`` the
   moment a record is parsed, naming exactly which field failed and why.  With
   plain dicts, invalid data silently passes through until it causes a confusing
   error somewhere downstream.

2. **Type safety** — After parsing, every field is the type its annotation
   declares.  ``course.credits`` is always an ``int``; you never get a string
   that looks like a number, or ``None`` where you expected a value.

3. **Serialisation** — ``model.model_dump()`` converts a validated object back
   into a plain dict suitable for JSON output, with the same field names the
   data source uses.  No manual dict construction needed.

4. **Self-documenting** — The model class is the authoritative description of
   what a course record looks like.  It is easier to read than a docstring
   listing field names and types in prose.

These models represent only the data that is currently available in the local
sample fixture.  Additional models for assignments, grades, and announcements
will be added in later phases.

All academic data modelled here is fictional and does not represent real
Purdue University records.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field, field_validator


class EnrollmentStatus(StrEnum):
    """Valid enrollment status values for a course.

    ``StrEnum`` (Python 3.11+) means the enum value *is* a string, so
    ``EnrollmentStatus.enrolled == "enrolled"`` is ``True`` and JSON
    serialisation works without a custom encoder.
    """

    enrolled = "enrolled"
    completed = "completed"
    dropped = "dropped"
    waitlisted = "waitlisted"


class Course(BaseModel):
    """A single course record as stored in the academic data source.

    Fields
    ------
    course_id
        Unique identifier used to look up a specific course.  Format used by
        the sample fixture: ``"<TERM>-<DEPT><NUM>"``  e.g. ``"2025SP-CS24300"``.
    course_code
        Human-readable department code and course number, e.g. ``"CS 243"``.
    course_name
        Full course title, e.g. ``"Artificial Intelligence Basics"``.
    semester
        Term in which the course is offered, e.g. ``"Spring 2025"``.
    credits
        Number of credit hours.  Must be zero or greater.
    enrollment_status
        Current enrollment status.  One of the :class:`EnrollmentStatus` values.
    """

    course_id: str = Field(..., min_length=1, description="Unique course identifier")
    course_code: str = Field(..., min_length=1, description="Department and course number")
    course_name: str = Field(..., min_length=1, description="Full course title")
    semester: str = Field(..., min_length=1, description="Academic term, e.g. 'Spring 2025'")
    credits: int = Field(..., ge=0, description="Credit hours (must be non-negative)")
    enrollment_status: EnrollmentStatus = Field(..., description="Current enrollment status")

    @field_validator("course_id", "course_code", "course_name", "semester", mode="before")
    @classmethod
    def strip_whitespace(cls, v: object) -> object:
        """Strip leading and trailing whitespace from string fields before validation."""
        if isinstance(v, str):
            return v.strip()
        return v
