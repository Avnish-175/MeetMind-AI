import asyncio
from datetime import datetime, timezone
import io
import logging
from pathlib import Path
import subprocess
import tempfile

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.ai.llm_service import LLMServiceError
from app.ai.vision_service import (
    analyze_frame_with_ollama_vision,
    check_ollama_vision_model_available,
)
from app.core.config import settings
from app.database.session import SessionLocal
from app.models.meeting import Meeting
from app.models.meeting_video_frame import MeetingVideoFrame
from app.models.meeting_visual_observation import MeetingVisualObservation
from app.services.media_service import (
    MediaProcessingError,
    _resolve_ffmpeg_executable,
    resolve_stored_frame_path,
)
from app.services.meeting_service import get_user_meeting

logger = logging.getLogger(__name__)

# Serialize local vision inference jobs to protect 8 GB RAM / RTX 2050 VRAM
_VISION_INFERENCE_LOCK = asyncio.Lock()


def _prepare_frame_for_inference(frame_path: Path) -> tuple[bytes, list[int]]:
    """Load and resize a single frame to VISION_MAX_IMAGE_DIMENSION and compute a compact signature.

    Uses Pillow when available and falls back to FFmpeg so no extra runtime dependency is required.
    """
    max_dim = max(128, int(settings.VISION_MAX_IMAGE_DIMENSION))

    try:
        from PIL import Image  # type: ignore[import-not-found]

        with Image.open(frame_path) as img:
            rgb_img = img.convert("RGB")
            if max(rgb_img.size) > max_dim:
                rgb_img.thumbnail((max_dim, max_dim))

            buf = io.BytesIO()
            rgb_img.save(buf, format="JPEG", quality=85)
            resized_bytes = buf.getvalue()

            sig_img = rgb_img.convert("L").resize((16, 16))
            signature = list(sig_img.getdata())
            sig_img.close()
            rgb_img.close()
            return resized_bytes, signature
    except ImportError:
        pass

    # Fallback: resize via FFmpeg into a temporary file, then read bytes
    ffmpeg_exe = _resolve_ffmpeg_executable()
    with tempfile.TemporaryDirectory(prefix="meetmind_vis_") as tmp_dir:
        out_path = Path(tmp_dir) / "resized.jpg"
        scale_expr = (
            f"scale='if(gte(iw,ih),min({max_dim},iw),-2)':'if(gte(iw,ih),-2,min({max_dim},ih))'"
        )
        cmd = [
            ffmpeg_exe,
            "-y",
            "-nostdin",
            "-i",
            str(frame_path),
            "-vf",
            scale_expr,
            "-q:v",
            "3",
            str(out_path),
        ]
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            shell=False,
            timeout=30,
            check=False,
        )
        if result.returncode == 0 and out_path.is_file() and out_path.stat().st_size > 0:
            resized_bytes = out_path.read_bytes()
        else:
            resized_bytes = frame_path.read_bytes()

        # Simple 64-bin byte distribution signature for near-duplicate detection
        signature = [0] * 64
        sample = resized_bytes[:32768]
        for b in sample:
            signature[b >> 2] += 1
        return resized_bytes, signature


def _frames_are_similar(sig_a: list[int] | None, sig_b: list[int]) -> bool:
    """Return True when two frame signatures are nearly identical."""
    if sig_a is None or len(sig_a) != len(sig_b) or not sig_b:
        return False

    # Pillow 16x16 grayscale pixels (0..255)
    if len(sig_b) == 256:
        total_diff = sum(abs(a - b) for a, b in zip(sig_a, sig_b))
        similarity = 1.0 - (total_diff / (256.0 * 255.0))
        return similarity >= float(settings.VISION_SIMILARITY_THRESHOLD)

    # Fallback histogram L1 similarity
    sum_a = sum(sig_a) or 1
    sum_b = sum(sig_b) or 1
    l1_diff = sum(abs((a / sum_a) - (b / sum_b)) for a, b in zip(sig_a, sig_b))
    similarity = 1.0 - (l1_diff / 2.0)
    return similarity >= float(settings.VISION_SIMILARITY_THRESHOLD)


def start_visual_analysis_job(
    db: Session,
    meeting_id: int,
    user_id: int,
) -> Meeting:
    """Validate ownership, video type, extracted frames, and lock before starting visual analysis."""
    meeting = db.scalar(
        select(Meeting)
        .where(Meeting.id == meeting_id, Meeting.user_id == user_id)
        .with_for_update()
    )
    if meeting is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Meeting not found.",
        )

    if meeting.media_type != "video":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Visual analysis is only supported for video meetings.",
        )

    if meeting.visual_analysis_status in ("pending", "processing"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Visual analysis is already in progress for this meeting.",
        )

    if meeting.video_processing_status != "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Extract video frames before starting visual analysis.",
        )

    frame_ids = list(
        db.scalars(
            select(MeetingVideoFrame.id)
            .where(
                MeetingVideoFrame.meeting_id == meeting.id,
                MeetingVideoFrame.user_id == user_id,
            )
            .order_by(MeetingVideoFrame.frame_index.asc())
        ).all()
    )
    if not frame_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No extracted video frames found for this meeting.",
        )

    max_to_analyze = max(1, int(settings.VISION_MAX_FRAMES_TO_ANALYZE))
    meeting.visual_analysis_status = "processing"
    meeting.visual_analysis_error = None
    meeting.visual_frames_total = min(len(frame_ids), max_to_analyze)
    meeting.visual_frames_processed = 0

    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to initialize visual analysis status.",
        ) from exc

    db.refresh(meeting)
    return meeting


async def process_visual_analysis_task(meeting_id: int) -> None:
    """Sequentially analyze extracted frames with local Ollama VLM and persist observations."""
    async with _VISION_INFERENCE_LOCK:
        db = SessionLocal()
        try:
            meeting = db.scalar(select(Meeting).where(Meeting.id == meeting_id))
            if meeting is None:
                logger.warning("Visual analysis skipped: meeting ID=%d not found.", meeting_id)
                return

            try:
                resolved_model = await check_ollama_vision_model_available()
            except LLMServiceError as exc:
                _mark_visual_analysis_failed(db, meeting_id, str(exc))
                return

            max_to_analyze = max(1, int(settings.VISION_MAX_FRAMES_TO_ANALYZE))
            frames = list(
                db.scalars(
                    select(MeetingVideoFrame)
                    .where(
                        MeetingVideoFrame.meeting_id == meeting.id,
                        MeetingVideoFrame.user_id == meeting.user_id,
                    )
                    .order_by(MeetingVideoFrame.frame_index.asc())
                    .limit(max_to_analyze)
                ).all()
            )
            if not frames:
                _mark_visual_analysis_failed(
                    db, meeting_id, "No extracted video frames available to analyze."
                )
                return

            # Clear prior observations so repeated runs are duplicate-resistant
            db.execute(
                delete(MeetingVisualObservation).where(
                    MeetingVisualObservation.meeting_id == meeting.id
                )
            )
            meeting.visual_frames_total = len(frames)
            meeting.visual_frames_processed = 0
            db.commit()

            prev_signature: list[int] | None = None
            failed_count = 0
            last_frame_error: str | None = None

            for idx, frame in enumerate(frames, start=1):
                # Check meeting still exists before each inference
                current_meeting = db.scalar(select(Meeting).where(Meeting.id == meeting_id))
                if current_meeting is None:
                    logger.info(
                        "Meeting ID=%d deleted during visual analysis; stopping.",
                        meeting_id,
                    )
                    return

                image_bytes: bytes | None = None
                try:
                    frame_path = resolve_stored_frame_path(frame.image_path, meeting_id)
                    image_bytes, signature = _prepare_frame_for_inference(frame_path)

                    if _frames_are_similar(prev_signature, signature):
                        obs_row = MeetingVisualObservation(
                            meeting_id=meeting_id,
                            user_id=current_meeting.user_id,
                            source_frame_id=frame.id,
                            timestamp_seconds=frame.timestamp_seconds,
                            observation="No significant visual change from the previous analyzed frame.",
                            visual_details={
                                "content_type": "other",
                                "visible_elements": [],
                                "uncertain_interpretations": [],
                                "skipped_reason": "nearly_identical_consecutive_frame",
                                "model_name": resolved_model,
                            },
                            analysis_status="skipped_duplicate",
                        )
                    else:
                        vlm_result = await analyze_frame_with_ollama_vision(
                            image_bytes=image_bytes,
                            timestamp_seconds=frame.timestamp_seconds,
                            model=resolved_model,
                        )
                        prev_signature = signature
                        obs_row = MeetingVisualObservation(
                            meeting_id=meeting_id,
                            user_id=current_meeting.user_id,
                            source_frame_id=frame.id,
                            timestamp_seconds=frame.timestamp_seconds,
                            observation=vlm_result["observation"],
                            visual_details=vlm_result["visual_details"],
                            analysis_status="completed",
                        )

                    db.add(obs_row)
                except (MediaProcessingError, LLMServiceError, OSError) as exc:
                    failed_count += 1
                    last_frame_error = str(exc)
                    logger.warning(
                        "Frame #%d (ID=%d) visual analysis failed for meeting ID=%d: %s",
                        frame.frame_index,
                        frame.id,
                        meeting_id,
                        exc,
                    )
                    db.add(
                        MeetingVisualObservation(
                            meeting_id=meeting_id,
                            user_id=current_meeting.user_id,
                            source_frame_id=frame.id,
                            timestamp_seconds=frame.timestamp_seconds,
                            observation="Visual analysis failed for this frame.",
                            visual_details={
                                "error": str(exc)[:500],
                                "model_name": resolved_model,
                            },
                            analysis_status="failed",
                        )
                    )
                finally:
                    # Release frame image buffer immediately after each inference
                    del image_bytes

                current_meeting.visual_frames_processed = idx
                db.commit()

            final_meeting = db.scalar(select(Meeting).where(Meeting.id == meeting_id))
            if final_meeting is None:
                return

            if failed_count == len(frames):
                final_meeting.visual_analysis_status = "failed"
                final_meeting.visual_analysis_error = (
                    last_frame_error or "All frames failed visual analysis."
                )[:1000]
            else:
                final_meeting.visual_analysis_status = "completed"
                final_meeting.visual_analyzed_at = datetime.now(timezone.utc)
                if failed_count > 0:
                    final_meeting.visual_analysis_error = (
                        f"{failed_count} of {len(frames)} frame(s) failed during analysis."
                    )
                else:
                    final_meeting.visual_analysis_error = None
            db.commit()

        except Exception as exc:
            db.rollback()
            logger.exception("Unexpected error during visual analysis for meeting ID=%d", meeting_id)
            _mark_visual_analysis_failed(db, meeting_id, f"Unexpected error: {exc}")
        finally:
            db.close()


def _mark_visual_analysis_failed(db: Session, meeting_id: int, error_message: str) -> None:
    """Persist failed visual analysis status safely."""
    try:
        meeting = db.scalar(select(Meeting).where(Meeting.id == meeting_id))
        if meeting is not None:
            meeting.visual_analysis_status = "failed"
            meeting.visual_analysis_error = error_message[:1000]
            db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Failed to persist visual analysis failure for meeting ID=%d", meeting_id)


def get_meeting_visual_analysis(
    db: Session,
    meeting_id: int,
    user_id: int,
) -> tuple[Meeting, list[MeetingVisualObservation]]:
    """Return the user's meeting and ordered timestamped visual observations."""
    meeting = get_user_meeting(db=db, meeting_id=meeting_id, user_id=user_id)
    stmt = (
        select(MeetingVisualObservation)
        .where(
            MeetingVisualObservation.meeting_id == meeting.id,
            MeetingVisualObservation.user_id == user_id,
        )
        .order_by(MeetingVisualObservation.timestamp_seconds.asc(), MeetingVisualObservation.id.asc())
    )
    observations = list(db.scalars(stmt).all())
    return meeting, observations


def get_meeting_visual_observation(
    db: Session,
    meeting_id: int,
    observation_id: int,
    user_id: int,
) -> MeetingVisualObservation:
    """Return a single timestamped visual observation owned by `user_id`."""
    stmt = select(MeetingVisualObservation).where(
        MeetingVisualObservation.id == observation_id,
        MeetingVisualObservation.meeting_id == meeting_id,
        MeetingVisualObservation.user_id == user_id,
    )
    observation = db.scalar(stmt)
    if observation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Visual observation not found.",
        )
    return observation
