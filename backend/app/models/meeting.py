from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

if TYPE_CHECKING:
    from app.models.calendar_event import CalendarEvent
    from app.models.meeting_analysis import MeetingAnalysis
    from app.models.meeting_multimodal_insight import MeetingMultimodalInsight
    from app.models.meeting_video_frame import MeetingVideoFrame
    from app.models.meeting_visual_observation import MeetingVisualObservation
    from app.models.note import Note
    from app.models.task import Task
    from app.models.transcript import MeetingTranscript
    from app.models.user import User


class Meeting(Base):
    """SQLAlchemy 2.0 Meeting model representing an uploaded meeting media file."""

    __tablename__ = "meetings"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    media_type: Mapped[str] = mapped_column(String(20), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(512), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    processing_status: Mapped[str] = mapped_column(
        String(32),
        default="uploaded",
        nullable=False,
    )
    processing_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    embedding_status: Mapped[str] = mapped_column(
        String(32),
        default="not_indexed",
        server_default="not_indexed",
        nullable=False,
    )
    embedding_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    indexed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    video_processing_status: Mapped[str] = mapped_column(
        String(32),
        default="not_started",
        server_default="not_started",
        nullable=False,
    )
    video_processing_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    frames_extracted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    visual_analysis_status: Mapped[str] = mapped_column(
        String(32),
        default="not_started",
        server_default="not_started",
        nullable=False,
    )
    visual_analysis_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    visual_frames_total: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
        nullable=False,
    )
    visual_frames_processed: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
        nullable=False,
    )
    visual_analyzed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    fusion_status: Mapped[str] = mapped_column(
        String(32),
        default="not_started",
        server_default="not_started",
        nullable=False,
    )
    fusion_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    fusion_windows_total: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
        nullable=False,
    )
    fusion_windows_processed: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
        nullable=False,
    )
    fusion_completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    user: Mapped["User"] = relationship(back_populates="meetings")
    transcript: Mapped["MeetingTranscript | None"] = relationship(
        back_populates="meeting",
        uselist=False,
        cascade="all, delete-orphan",
    )
    analysis: Mapped["MeetingAnalysis | None"] = relationship(
        back_populates="meeting",
        uselist=False,
        cascade="all, delete-orphan",
    )
    tasks: Mapped[list["Task"]] = relationship(back_populates="meeting")
    calendar_events: Mapped[list["CalendarEvent"]] = relationship(back_populates="meeting")
    notes: Mapped[list["Note"]] = relationship(back_populates="meeting")
    video_frames: Mapped[list["MeetingVideoFrame"]] = relationship(
        back_populates="meeting",
        cascade="all, delete-orphan",
        order_by="MeetingVideoFrame.frame_index",
    )
    visual_observations: Mapped[list["MeetingVisualObservation"]] = relationship(
        back_populates="meeting",
        cascade="all, delete-orphan",
        order_by="MeetingVisualObservation.timestamp_seconds",
    )
    multimodal_insights: Mapped[list["MeetingMultimodalInsight"]] = relationship(
        back_populates="meeting",
        cascade="all, delete-orphan",
        order_by="MeetingMultimodalInsight.timestamp_start",
    )
