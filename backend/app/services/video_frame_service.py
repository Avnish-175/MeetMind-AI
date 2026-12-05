from datetime import datetime, timezone
import logging
from pathlib import Path

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database.session import SessionLocal
from app.models.meeting import Meeting
from app.models.meeting_video_frame import MeetingVideoFrame
from app.services.media_service import (
    MediaProcessingError,
    delete_meeting_frames_dir,
    extract_video_frames,
    resolve_stored_frame_path,
)
from app.services.meeting_service import get_user_meeting

logger = logging.getLogger(__name__)


def start_video_frame_extraction(
    db: Session,
    meeting_id: int,
    user_id: int,
) -> Meeting:
    """Validate ownership and state with a row lock, then mark video processing as in progress."""
    stmt = (
        select(Meeting)
        .where(
            Meeting.id == meeting_id,
            Meeting.user_id == user_id,
        )
        .with_for_update()
    )
    meeting = db.scalar(stmt)
    if meeting is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Meeting not found.",
        )

    if meeting.media_type != "video":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Video frame extraction is only supported for video meetings.",
        )

    if meeting.video_processing_status in ("pending", "processing"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Video frame extraction is already in progress for this meeting.",
        )

    meeting.video_processing_status = "processing"
    meeting.video_processing_error = None

    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update video processing status.",
        ) from exc

    db.refresh(meeting)
    return meeting


def process_video_frame_extraction_task(
    meeting_id: int,
    interval_seconds: float | None = None,
    max_frames: int | None = None,
) -> None:
    """Background task to extract representative frames and persist frame metadata."""
    db = SessionLocal()
    try:
        meeting = db.scalar(select(Meeting).where(Meeting.id == meeting_id))
        if meeting is None:
            logger.warning("Background frame extraction skipped: meeting ID=%d not found.", meeting_id)
            return

        result = extract_video_frames(
            storage_path=meeting.storage_path,
            meeting_id=meeting.id,
            interval_seconds=interval_seconds,
            max_frames=max_frames,
        )

        # Re-verify meeting still exists in case it was deleted while FFmpeg ran
        meeting = db.scalar(select(Meeting).where(Meeting.id == meeting_id))
        if meeting is None:
            logger.info(
                "Meeting ID=%d was deleted during frame extraction; cleaning up extracted frames.",
                meeting_id,
            )
            delete_meeting_frames_dir(meeting_id)
            return

        # Replace existing frame metadata so repeated extractions do not duplicate rows
        db.execute(
            delete(MeetingVideoFrame).where(MeetingVideoFrame.meeting_id == meeting.id)
        )

        for frame in result.frames:
            db.add(
                MeetingVideoFrame(
                    meeting_id=meeting.id,
                    user_id=meeting.user_id,
                    frame_index=frame.frame_index,
                    timestamp_seconds=frame.timestamp_seconds,
                    image_path=frame.image_path,
                    extraction_status="extracted",
                )
            )

        meeting.video_processing_status = "completed"
        meeting.video_processing_error = None
        meeting.frames_extracted_at = datetime.now(timezone.utc)
        if meeting.duration_seconds is None and result.duration_seconds is not None:
            meeting.duration_seconds = result.duration_seconds

        db.commit()
        logger.info(
            "Background frame extraction completed for meeting ID=%d (%d frames).",
            meeting_id,
            len(result.frames),
        )
    except MediaProcessingError as exc:
        db.rollback()
        _mark_video_processing_failed(db, meeting_id, str(exc))
    except Exception as exc:
        db.rollback()
        logger.exception("Unexpected error during video frame extraction for meeting ID=%d", meeting_id)
        _mark_video_processing_failed(db, meeting_id, f"Unexpected error: {exc}")
    finally:
        db.close()


def _mark_video_processing_failed(db: Session, meeting_id: int, error_message: str) -> None:
    """Persist failed video processing status safely."""
    try:
        meeting = db.scalar(select(Meeting).where(Meeting.id == meeting_id))
        if meeting is not None:
            meeting.video_processing_status = "failed"
            meeting.video_processing_error = error_message[:1000]
            db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Failed to persist video processing failure for meeting ID=%d", meeting_id)


def list_meeting_video_frames(
    db: Session,
    meeting_id: int,
    user_id: int,
) -> tuple[Meeting, list[MeetingVideoFrame]]:
    """Return the user's meeting and its ordered extracted video frames."""
    meeting = get_user_meeting(db=db, meeting_id=meeting_id, user_id=user_id)
    stmt = (
        select(MeetingVideoFrame)
        .where(
            MeetingVideoFrame.meeting_id == meeting.id,
            MeetingVideoFrame.user_id == user_id,
        )
        .order_by(MeetingVideoFrame.frame_index.asc())
    )
    frames = list(db.scalars(stmt).all())
    return meeting, frames


def get_meeting_video_frame_file(
    db: Session,
    meeting_id: int,
    frame_id: int,
    user_id: int,
) -> Path:
    """Verify ownership and safely resolve the image file path for a video frame."""
    stmt = select(MeetingVideoFrame).where(
        MeetingVideoFrame.id == frame_id,
        MeetingVideoFrame.meeting_id == meeting_id,
        MeetingVideoFrame.user_id == user_id,
    )
    frame = db.scalar(stmt)
    if frame is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video frame not found.",
        )

    try:
        return resolve_stored_frame_path(frame.image_path, meeting_id)
    except MediaProcessingError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
