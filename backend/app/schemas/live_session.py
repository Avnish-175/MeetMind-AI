from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.meeting import MeetingResponse
from app.schemas.transcript import MeetingTranscriptResponse


CaptureMode = Literal["microphone", "tab_audio"]


class LiveSessionCreateRequest(BaseModel):
    """Request payload to start a new live meeting capture session."""

    title: str = Field(..., min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    capture_mode: CaptureMode = "microphone"

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Meeting title must not be empty.")
        return stripped

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped if stripped else None


class LiveSessionCreateResponse(BaseModel):
    """Response returned when a live capture session and single-use WS ticket are created."""

    session_id: str
    ws_ticket: str
    expires_in_seconds: int
    capture_mode: CaptureMode
    status: str
    sample_rate: int


class LiveSessionStatusResponse(BaseModel):
    """Current live session state and accumulated transcript segments."""

    session_id: str
    title: str
    description: str | None
    capture_mode: CaptureMode
    status: str
    duration_seconds: float
    language: str | None = None
    segments: list[dict[str, Any]]
    full_text: str


class LiveSessionFinalizeResponse(BaseModel):
    """Response returned after finalizing a live session into a Meeting + MeetingTranscript."""

    meeting: MeetingResponse
    transcript: MeetingTranscriptResponse | None = None
    analysis_started: bool = False
    indexing_started: bool = False
    message: str


class LiveSessionCancelResponse(BaseModel):
    """Response returned after canceling and cleaning up a live session."""

    session_id: str
    status: str
    message: str
