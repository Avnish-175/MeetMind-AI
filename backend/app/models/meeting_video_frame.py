from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

if TYPE_CHECKING:
    from app.models.meeting import Meeting
    from app.models.user import User


class MeetingVideoFrame(Base):
    """SQLAlchemy 2.0 model storing metadata for an extracted meeting video frame."""

    __tablename__ = "meeting_video_frames"
    __table_args__ = (
        UniqueConstraint("meeting_id", "frame_index", name="uq_meeting_video_frames_meeting_index"),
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
    frame_index: Mapped[int] = mapped_column(Integer, nullable=False)
    timestamp_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    image_path: Mapped[str] = mapped_column(String(512), nullable=False)
    extraction_status: Mapped[str] = mapped_column(
        String(32),
        default="extracted",
        server_default="extracted",
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    meeting: Mapped["Meeting"] = relationship(back_populates="video_frames")
    user: Mapped["User"] = relationship()
