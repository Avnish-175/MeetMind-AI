import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import logging
from pathlib import Path
import secrets
import shutil
import tempfile
import threading
from typing import Any
import uuid

from fastapi import HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import PROJECT_ROOT, settings
from app.models.meeting import Meeting
from app.models.transcript import MeetingTranscript
from app.services.live_transcription_service import (
    LIVE_BYTES_PER_SECOND,
    LIVE_SAMPLE_RATE,
    WINDOW_TRIGGER_BYTES,
    copy_pcm_file_to_wav,
    transcribe_pcm_window,
)
from app.services.storage_service import _get_upload_dir

logger = logging.getLogger(__name__)

WS_TICKET_TTL_SECONDS = 60
MAX_CONCURRENT_SESSIONS_PER_USER = 1
MAX_AUDIO_CHUNK_BYTES = 512 * 1024  # 512 KB per WS binary frame
MAX_SESSION_DURATION_SECONDS = 2 * 60 * 60  # 2 hours
MAX_SESSION_AUDIO_BYTES = MAX_SESSION_DURATION_SECONDS * LIVE_BYTES_PER_SECOND
ABANDONED_SESSION_TTL_SECONDS = 15 * 60  # 15 minutes


@dataclass
class LiveSession:
    """Process-local state for an active or recently disconnected live meeting session."""

    session_id: str
    user_id: int
    title: str
    description: str | None
    capture_mode: str
    ws_ticket: str
    ticket_expires_at: datetime
    temp_dir: Path
    pcm_path: Path
    ticket_used: bool = False
    status: str = "created"  # created | active | paused | disconnected | finalizing | finalized | canceled
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    last_activity_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    total_bytes_received: int = 0
    last_processed_byte: int = 0
    segments: list[dict[str, Any]] = field(default_factory=list)
    language: str | None = None
    language_probability: float | None = None
    model_name: str = settings.WHISPER_MODEL_SIZE
    is_transcribing: bool = False
    io_lock: threading.Lock = field(default_factory=threading.Lock)
    transcribe_lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    @property
    def duration_seconds(self) -> float:
        return round(self.total_bytes_received / LIVE_BYTES_PER_SECOND, 2)

    @property
    def full_text(self) -> str:
        return " ".join(str(seg.get("text", "")).strip() for seg in self.segments).strip()


_sessions_lock = threading.Lock()
_active_sessions: dict[str, LiveSession] = {}


def _cleanup_session_files(session: LiveSession) -> None:
    """Remove temporary PCM directory for a live session."""
    try:
        if session.temp_dir.exists():
            shutil.rmtree(session.temp_dir, ignore_errors=True)
    except Exception:
        logger.warning(
            "Failed to clean up temp directory for live session %s",
            session.session_id,
            exc_info=True,
        )


def _prune_abandoned_sessions_locked() -> None:
    """Clean up expired unused or long-abandoned sessions. Caller must hold _sessions_lock."""
    now = datetime.now(timezone.utc)
    to_remove: list[str] = []

    for sid, sess in _active_sessions.items():
        if sess.status in {"finalized", "canceled"}:
            to_remove.append(sid)
            continue
        if sess.status == "created" and not sess.ticket_used and now > sess.ticket_expires_at + timedelta(minutes=2):
            to_remove.append(sid)
            continue
        if (
            sess.status in {"disconnected", "active", "paused"}
            and (now - sess.last_activity_at).total_seconds() > ABANDONED_SESSION_TTL_SECONDS
        ):
            to_remove.append(sid)

    for sid in to_remove:
        sess = _active_sessions.pop(sid, None)
        if sess is not None:
            _cleanup_session_files(sess)
            logger.info("Cleaned up abandoned live session %s", sid)


def create_live_session(
    user_id: int,
    title: str,
    description: str | None,
    capture_mode: str,
) -> LiveSession:
    """Create a new process-local live capture session with a short-lived single-use WS ticket."""
    with _sessions_lock:
        _prune_abandoned_sessions_locked()

        user_active_count = sum(
            1
            for sess in _active_sessions.values()
            if sess.user_id == user_id and sess.status in {"created", "active", "paused"}
        )
        if user_active_count >= MAX_CONCURRENT_SESSIONS_PER_USER:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="You already have an active live meeting session. Please stop or cancel it before starting another.",
            )

        session_id = uuid.uuid4().hex
        ws_ticket = secrets.token_urlsafe(32)
        temp_dir = Path(tempfile.mkdtemp(prefix=f"meetmind_live_{session_id[:8]}_"))
        pcm_path = temp_dir / "capture.pcm"
        pcm_path.touch()

        session = LiveSession(
            session_id=session_id,
            user_id=user_id,
            title=title,
            description=description,
            capture_mode=capture_mode,
            ws_ticket=ws_ticket,
            ticket_expires_at=datetime.now(timezone.utc) + timedelta(seconds=WS_TICKET_TTL_SECONDS),
            temp_dir=temp_dir,
            pcm_path=pcm_path,
        )
        _active_sessions[session_id] = session
        return session


def get_owned_live_session(session_id: str, user_id: int) -> LiveSession:
    """Retrieve a live session and verify ownership."""
    with _sessions_lock:
        _prune_abandoned_sessions_locked()
        session = _active_sessions.get(session_id)
        if session is None or session.user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Live session not found.",
            )
        return session


def consume_ws_ticket(session_id: str, ticket: str | None) -> LiveSession | None:
    """Validate and atomically consume a single-use WebSocket ticket."""
    if not ticket:
        return None

    now = datetime.now(timezone.utc)
    with _sessions_lock:
        session = _active_sessions.get(session_id)
        if session is None:
            return None
        if session.ticket_used:
            return None
        if now > session.ticket_expires_at:
            return None
        if not secrets.compare_digest(session.ws_ticket, ticket):
            return None
        if session.status in {"finalizing", "finalized", "canceled"}:
            return None

        session.ticket_used = True
        session.status = "active"
        session.last_activity_at = now
        return session


def append_audio_chunk(session: LiveSession, chunk: bytes) -> tuple[bool, str | None]:
    """Append a validated PCM chunk to the session's disk buffer.

    Returns (accepted, error_message).
    """
    if not chunk:
        return False, None
    if len(chunk) > MAX_AUDIO_CHUNK_BYTES:
        return False, "Audio chunk exceeds maximum allowed frame size."
    if session.status != "active":
        return False, None

    with session.io_lock:
        if session.total_bytes_received + len(chunk) > MAX_SESSION_AUDIO_BYTES:
            return False, "Maximum live session duration (2 hours) reached."
        with session.pcm_path.open("ab") as f:
            f.write(chunk)
        session.total_bytes_received += len(chunk)
        session.last_activity_at = datetime.now(timezone.utc)

    return True, None


def should_run_incremental_transcription(session: LiveSession) -> bool:
    """Return True if enough un-transcribed audio has accumulated for a window."""
    if session.is_transcribing or session.status not in {"active", "paused"}:
        return False
    pending_bytes = session.total_bytes_received - session.last_processed_byte
    return pending_bytes >= WINDOW_TRIGGER_BYTES


async def run_incremental_transcription_step(
    session: LiveSession,
    flush_tail: bool = False,
) -> list[dict[str, Any]]:
    """Run one incremental Faster-Whisper window in a worker thread."""
    async with session.transcribe_lock:
        with session.io_lock:
            target_end = session.total_bytes_received
            last_byte = session.last_processed_byte

        if target_end <= last_byte:
            return []
        if not flush_tail and (target_end - last_byte) < WINDOW_TRIGGER_BYTES:
            return []

        session.is_transcribing = True
        try:
            next_id = len(session.segments) + 1
            prev_text = str(session.segments[-1]["text"]) if session.segments else ""

            result = await asyncio.to_thread(
                transcribe_pcm_window,
                session.pcm_path,
                last_byte,
                target_end,
                next_id,
                prev_text,
            )

            session.last_processed_byte = result.processed_until_byte
            session.model_name = result.model_name
            if result.language:
                session.language = result.language
            if result.language_probability is not None:
                session.language_probability = result.language_probability
            if result.new_segments:
                session.segments.extend(result.new_segments)

            return result.new_segments
        finally:
            session.is_transcribing = False


def mark_session_disconnected(session: LiveSession) -> None:
    """Mark an open session as disconnected without discarding buffered audio."""
    with _sessions_lock:
        if session.status in {"active", "paused", "created"}:
            session.status = "disconnected"
            session.last_activity_at = datetime.now(timezone.utc)


def cancel_live_session(session_id: str, user_id: int) -> None:
    """Cancel a live session, verify ownership, and remove all temporary files."""
    session = get_owned_live_session(session_id, user_id)
    with _sessions_lock:
        session.status = "canceled"
        _active_sessions.pop(session_id, None)
    _cleanup_session_files(session)


async def finalize_live_session(
    db: Session,
    session_id: str,
    user_id: int,
) -> tuple[Meeting, MeetingTranscript | None]:
    """Finalize a live session: transcribe tail audio, write WAV to storage, and save Meeting + MeetingTranscript."""
    session = get_owned_live_session(session_id, user_id)

    if session.status == "finalizing":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Live session is already being finalized.",
        )

    session.status = "finalizing"

    try:
        with session.io_lock:
            total_bytes = session.total_bytes_received

        if total_bytes <= 0 or not session.pcm_path.is_file():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No audio was captured during this live session.",
            )

        # Transcribe any remaining tail audio
        await run_incremental_transcription_step(session, flush_tail=True)

        # Save complete audio as a standard WAV file in the existing uploads directory
        upload_dir = _get_upload_dir()
        server_filename = f"{uuid.uuid4().hex}.wav"
        target_wav_path = (upload_dir / server_filename).resolve()
        if target_wav_path.parent != upload_dir:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Invalid storage destination.",
            )

        written_bytes = await asyncio.to_thread(
            copy_pcm_file_to_wav,
            session.pcm_path,
            target_wav_path,
        )
        if written_bytes <= 0 or not target_wav_path.is_file():
            target_wav_path.unlink(missing_ok=True)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Captured audio was empty.",
            )

        file_size_bytes = target_wav_path.stat().st_size
        duration_seconds = round(written_bytes / LIVE_BYTES_PER_SECOND, 3)

        try:
            relative_storage_path = target_wav_path.relative_to(
                PROJECT_ROOT.resolve()
            ).as_posix()
        except ValueError:
            relative_storage_path = server_filename

        full_text = session.full_text
        has_transcript = bool(full_text and session.segments)

        meeting = Meeting(
            user_id=user_id,
            title=session.title,
            description=session.description,
            media_type="audio",
            original_filename=f"live-meeting-{session.session_id[:8]}.wav",
            storage_path=relative_storage_path,
            mime_type="audio/wav",
            file_size_bytes=file_size_bytes,
            duration_seconds=duration_seconds,
            processing_status="transcribed" if has_transcript else "uploaded",
            processing_error=None,
        )
        db.add(meeting)
        db.flush()

        transcript: MeetingTranscript | None = None
        if has_transcript:
            transcript = MeetingTranscript(
                meeting_id=meeting.id,
                full_text=full_text,
                language=session.language,
                language_probability=session.language_probability,
                duration_seconds=duration_seconds,
                model_name=session.model_name,
                segments=list(session.segments),
            )
            db.add(transcript)

        try:
            db.commit()
        except SQLAlchemyError as exc:
            db.rollback()
            target_wav_path.unlink(missing_ok=True)
            logger.error("Failed to persist finalized live meeting: %s", exc, exc_info=True)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to save finalized live meeting.",
            ) from exc

        db.refresh(meeting)
        if transcript is not None:
            db.refresh(transcript)

        session.status = "finalized"
        return meeting, transcript
    finally:
        with _sessions_lock:
            _active_sessions.pop(session_id, None)
        _cleanup_session_files(session)
