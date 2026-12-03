from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

NoteType = Literal["Personal", "Meeting"]


class NoteCreate(BaseModel):
    """Request schema to create a personal or meeting-linked smart note."""

    title: str = Field(..., min_length=1, max_length=255)
    content: str = ""
    note_type: NoteType = "Personal"
    meeting_id: int | None = None
    is_pinned: bool = False

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Note title must not be empty.")
        return stripped


class NoteUpdate(BaseModel):
    """Request schema to update a smart note."""

    title: str | None = Field(default=None, min_length=1, max_length=255)
    content: str | None = None
    note_type: NoteType | None = None
    is_pinned: bool | None = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Note title must not be empty.")
        return stripped


class NoteResponse(BaseModel):
    """API response schema for a smart note."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    title: str
    content: str
    note_type: str
    meeting_id: int | None
    meeting_title: str | None = None
    is_pinned: bool
    created_at: datetime
    updated_at: datetime


class NoteListResponse(BaseModel):
    """List response for smart notes."""

    items: list[NoteResponse]
    total: int
