from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

EventSourceType = Literal["Manual", "Meeting", "Task"]
EventType = Literal["General", "Meeting", "Task", "Reminder", "Personal", "Deadline"]


class CalendarEventCreate(BaseModel):
    """Request schema to create a calendar event."""

    title: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    start_datetime: datetime
    end_datetime: datetime
    all_day: bool = False
    location: str | None = Field(default=None, max_length=255)
    event_type: EventType = "General"
    reminder_minutes: int | None = Field(default=None, ge=0, le=43200)
    source_type: EventSourceType = "Manual"
    meeting_id: int | None = None
    task_id: int | None = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Event title must not be empty.")
        return stripped

    @model_validator(mode="after")
    def validate_datetime_range(self) -> "CalendarEventCreate":
        if self.end_datetime <= self.start_datetime:
            raise ValueError("end_datetime must be later than start_datetime.")
        return self


class CalendarEventUpdate(BaseModel):
    """Request schema to update a calendar event."""

    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    start_datetime: datetime | None = None
    end_datetime: datetime | None = None
    all_day: bool | None = None
    location: str | None = Field(default=None, max_length=255)
    event_type: EventType | None = None
    reminder_minutes: int | None = Field(default=None, ge=0, le=43200)
    clear_reminder: bool = False

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Event title must not be empty.")
        return stripped

    @model_validator(mode="after")
    def validate_partial_datetime_range(self) -> "CalendarEventUpdate":
        if (
            self.start_datetime is not None
            and self.end_datetime is not None
            and self.end_datetime <= self.start_datetime
        ):
            raise ValueError("end_datetime must be later than start_datetime.")
        return self


class CalendarEventResponse(BaseModel):
    """API response schema for a calendar event with linked references and reminder time."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    title: str
    description: str | None
    start_datetime: datetime
    end_datetime: datetime
    all_day: bool
    location: str | None
    event_type: str
    reminder_minutes: int | None
    reminder_at: datetime | None = None
    source_type: str
    meeting_id: int | None
    task_id: int | None
    meeting_title: str | None = None
    task_title: str | None = None
    has_overlap: bool = False
    created_at: datetime
    updated_at: datetime


class CalendarEventListResponse(BaseModel):
    """List response for calendar events."""

    items: list[CalendarEventResponse]
    total: int
