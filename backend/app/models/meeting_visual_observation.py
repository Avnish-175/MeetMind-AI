from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, DateTime, Float, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

if TYPE_CHECKING:
    from app.models.meeting import Meeting
    from app.models.meeting_video_frame import MeetingVideoFrame
    from app.models.user import User


class MeetingVisualObservation(Base):
    """SQLAlchemy 2.0 model storing a timestamped visual observation linked to a source frame."""

    __tablename__ = "meeting_visual_observations"
    __table_args__ = (
        UniqueConstraint(
            "meeting_id",
            "source_frame_id",
            name="uq_visual_obs_meeting_frame",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    meeting_id: Mapped[int] = mapped_column(
        ForeignKey("meetings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_frame_id: Mapped[int] = mapped_column(
        ForeignKey("meeting_video_frames.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    timestamp_seconds: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    observation: Mapped[str] = mapped_column(Text, nullable=False)
    visual_details: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    analysis_status: Mapped[str] = mapped_column(
        String(32),
        default="completed",
        server_default="completed",
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    meeting: Mapped["Meeting"] = relationship(back_populates="visual_observations")
    user: Mapped["User"] = relationship()
    source_frame: Mapped["MeetingVideoFrame"] = relationship()
