"""Request/response schemas for the todo API."""

from typing import Annotated, Optional

from pydantic import BaseModel, ConfigDict, StrictBool, StringConstraints, field_validator

MAX_TITLE_LENGTH = 200

# Stripped before length checks: whitespace-only titles are rejected (422),
# and the 200-char limit applies to the stripped title.
Title = Annotated[
    str,
    StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=MAX_TITLE_LENGTH),
]


class TodoCreate(BaseModel):
    title: Title


class TodoUpdate(BaseModel):
    """Both fields optional, but an explicit null is rejected (422)."""

    title: Optional[Title] = None
    completed: Optional[StrictBool] = None

    @field_validator("title", "completed", mode="before")
    @classmethod
    def _no_null(cls, value):
        if value is None:
            raise ValueError("must not be null")
        return value


class Todo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    completed: bool
    created_at: str
