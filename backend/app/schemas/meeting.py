from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class MeetingCreateMetadata(BaseModel):
    """Validated metadata for creating a new meeting."""

    title: str = Field(..., min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)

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


class MeetingResponse(BaseModel):
    """Safe meeting representation returned by API endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    title: str
    description: str | None
    media_type: Literal["audio", "video"]
    original_filename: str
    mime_type: str
    file_size_bytes: int
    duration_seconds: float | None
    processing_status: str
    processing_error: str | None = None
    embedding_status: str = "not_indexed"
    embedding_error: str | None = None
    indexed_at: datetime | None = None
    video_processing_status: str = "not_started"
    video_processing_error: str | None = None
    frames_extracted_at: datetime | None = None
    visual_analysis_status: str = "not_started"
    visual_analysis_error: str | None = None
    visual_frames_total: int = 0
    visual_frames_processed: int = 0
    visual_analyzed_at: datetime | None = None
    fusion_status: str = "not_started"
    fusion_error: str | None = None
    fusion_windows_total: int = 0
    fusion_windows_processed: int = 0
    fusion_completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class MeetingListResponse(BaseModel):
    """Paginated/structured list of meetings belonging to the authenticated user."""

    items: list[MeetingResponse]
    total: int


class TranscriptionStartResponse(BaseModel):
    """Response returned when a meeting transcription job is accepted."""

    meeting_id: int
    processing_status: str
    message: str


class IndexingStartResponse(BaseModel):
    """Response returned when a meeting embedding indexing job is accepted."""

    meeting_id: int
    embedding_status: str
    message: str


class IndexingStatusResponse(BaseModel):
    """Current embedding indexing status for a meeting."""

    meeting_id: int
    embedding_status: str
    embedding_error: str | None = None
    indexed_at: datetime | None = None
    chunk_count: int = 0


class VideoFrameExtractionRequest(BaseModel):
    """Optional configuration overrides for video frame extraction."""

    interval_seconds: float | None = Field(default=None, gt=0, le=3600)
    max_frames: int | None = Field(default=None, ge=1, le=200)


class VideoFrameExtractionStartResponse(BaseModel):
    """Response returned when a video frame extraction job is accepted."""

    meeting_id: int
    video_processing_status: str
    message: str


class VideoFrameResponse(BaseModel):
    """Metadata for a single extracted video frame."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    meeting_id: int
    frame_index: int
    timestamp_seconds: float
    image_path: str
    extraction_status: str
    created_at: datetime


class MeetingVideoFramesResponse(BaseModel):
    """Video processing status and extracted frames for a meeting."""

    meeting_id: int
    video_processing_status: str
    video_processing_error: str | None = None
    frames_extracted_at: datetime | None = None
    frames: list[VideoFrameResponse]
    total: int


class VisualAnalysisStartResponse(BaseModel):
    """Response returned when a visual analysis job is accepted."""

    meeting_id: int
    visual_analysis_status: str
    visual_frames_total: int
    message: str


class VisualObservationResponse(BaseModel):
    """Timestamped visual observation linked to its source video frame."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    meeting_id: int
    source_frame_id: int
    timestamp_seconds: float
    observation: str
    visual_details: dict[str, Any] | None = None
    analysis_status: str
    created_at: datetime


class MeetingVisualAnalysisResponse(BaseModel):
    """Visual analysis status, progress, and timestamped observations for a meeting."""

    meeting_id: int
    visual_analysis_status: str
    visual_analysis_error: str | None = None
    visual_frames_total: int = 0
    visual_frames_processed: int = 0
    visual_analyzed_at: datetime | None = None
    observations: list[VisualObservationResponse]
    total: int


class MultimodalFusionStartResponse(BaseModel):
    """Response returned when a multimodal fusion job is accepted."""

    meeting_id: int
    fusion_status: str
    fusion_windows_total: int
    message: str


class MultimodalInsightResponse(BaseModel):
    """Chronological multimodal insight grounded in audio and/or visual evidence."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    meeting_id: int
    timestamp_start: float
    timestamp_end: float
    insight: str
    category: str
    audio_segment_ids: list[int]
    visual_observation_ids: list[int]
    evidence_summary: dict[str, Any] | None = None
    created_at: datetime


class MeetingMultimodalFusionResponse(BaseModel):
    """Multimodal fusion status, progress, and chronological fused insights."""

    meeting_id: int
    fusion_status: str
    fusion_error: str | None = None
    fusion_windows_total: int = 0
    fusion_windows_processed: int = 0
    fusion_completed_at: datetime | None = None
    insights: list[MultimodalInsightResponse]
    total: int
