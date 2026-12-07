import asyncio
import json
import logging

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    Query,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user
from app.database.dependencies import get_db
from app.models.user import User
from app.schemas.live_session import (
    LiveSessionCancelResponse,
    LiveSessionCreateRequest,
    LiveSessionCreateResponse,
    LiveSessionFinalizeResponse,
    LiveSessionStatusResponse,
)
from app.schemas.meeting import MeetingResponse
from app.schemas.transcript import MeetingTranscriptResponse
from app.services.analysis_orchestrator import (
    process_meeting_analysis_task,
    start_meeting_analysis_job,
)
from app.services.indexing_service import (
    process_meeting_indexing_task,
    start_meeting_indexing_job,
)
from app.services.live_session_service import (
    WS_TICKET_TTL_SECONDS,
    append_audio_chunk,
    cancel_live_session,
    consume_ws_ticket,
    create_live_session,
    finalize_live_session,
    get_owned_live_session,
    mark_session_disconnected,
    run_incremental_transcription_step,
    should_run_incremental_transcription,
)
from app.services.live_transcription_service import LIVE_SAMPLE_RATE
from app.services.transcription_service import TranscriptionError

router = APIRouter(prefix="/api/v1/live-sessions", tags=["Live Sessions"])
logger = logging.getLogger(__name__)


@router.post(
    "",
    response_model=LiveSessionCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_session(
    payload: LiveSessionCreateRequest,
    current_user: User = Depends(get_current_user),
) -> LiveSessionCreateResponse:
    """Create an authenticated live capture session and issue a single-use WebSocket ticket."""
    session = create_live_session(
        user_id=current_user.id,
        title=payload.title,
        description=payload.description,
        capture_mode=payload.capture_mode,
    )
    return LiveSessionCreateResponse(
        session_id=session.session_id,
        ws_ticket=session.ws_ticket,
        expires_in_seconds=WS_TICKET_TTL_SECONDS,
        capture_mode=session.capture_mode,  # type: ignore[arg-type]
        status=session.status,
        sample_rate=LIVE_SAMPLE_RATE,
    )


@router.get(
    "/{session_id}",
    response_model=LiveSessionStatusResponse,
    status_code=status.HTTP_200_OK,
)
def get_session_status(
    session_id: str,
    current_user: User = Depends(get_current_user),
) -> LiveSessionStatusResponse:
    """Return current live session state and accumulated transcript segments."""
    session = get_owned_live_session(session_id=session_id, user_id=current_user.id)
    return LiveSessionStatusResponse(
        session_id=session.session_id,
        title=session.title,
        description=session.description,
        capture_mode=session.capture_mode,  # type: ignore[arg-type]
        status=session.status,
        duration_seconds=session.duration_seconds,
        language=session.language,
        segments=list(session.segments),
        full_text=session.full_text,
    )


@router.post(
    "/{session_id}/finalize",
    response_model=LiveSessionFinalizeResponse,
    status_code=status.HTTP_200_OK,
)
async def finalize_session(
    session_id: str,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LiveSessionFinalizeResponse:
    """Finalize a live session, save WAV + Meeting + MeetingTranscript, and trigger post-meeting intelligence."""
    meeting, transcript = await finalize_live_session(
        db=db,
        session_id=session_id,
        user_id=current_user.id,
    )

    analysis_started = False
    indexing_started = False

    if transcript is not None and (transcript.full_text or "").strip():
        try:
            start_meeting_analysis_job(db=db, meeting_id=meeting.id, user_id=current_user.id)
            background_tasks.add_task(process_meeting_analysis_task, meeting.id)
            analysis_started = True
        except Exception as exc:
            logger.warning(
                "Could not auto-start post-meeting analysis for live meeting ID=%d: %s",
                meeting.id,
                exc,
            )

        try:
            start_meeting_indexing_job(db=db, meeting_id=meeting.id, user_id=current_user.id)
            background_tasks.add_task(process_meeting_indexing_task, meeting.id)
            indexing_started = True
        except Exception as exc:
            logger.warning(
                "Could not auto-start post-meeting indexing for live meeting ID=%d: %s",
                meeting.id,
                exc,
            )

        db.refresh(meeting)

    return LiveSessionFinalizeResponse(
        meeting=MeetingResponse.model_validate(meeting),
        transcript=(
            MeetingTranscriptResponse.model_validate(transcript)
            if transcript is not None
            else None
        ),
        analysis_started=analysis_started,
        indexing_started=indexing_started,
        message=(
            "Live meeting saved and post-meeting analysis started."
            if analysis_started
            else "Live meeting audio saved."
        ),
    )


@router.post(
    "/{session_id}/cancel",
    response_model=LiveSessionCancelResponse,
    status_code=status.HTTP_200_OK,
)
def cancel_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
) -> LiveSessionCancelResponse:
    """Cancel an active or disconnected live session and remove temporary audio."""
    cancel_live_session(session_id=session_id, user_id=current_user.id)
    return LiveSessionCancelResponse(
        session_id=session_id,
        status="canceled",
        message="Live session canceled and temporary audio cleaned up.",
    )


@router.websocket("/{session_id}/ws")
async def stream_live_audio(
    websocket: WebSocket,
    session_id: str,
    ticket: str | None = Query(default=None),
) -> None:
    """WebSocket endpoint for streaming normalized 16 kHz mono PCM audio frames."""
    session = consume_ws_ticket(session_id=session_id, ticket=ticket)
    if session is None:
        await websocket.close(code=1008)
        return

    await websocket.accept()
    send_lock = asyncio.Lock()
    active_transcribe_task: asyncio.Task[None] | None = None

    async def safe_send(payload: dict) -> None:
        async with send_lock:
            try:
                await websocket.send_json(payload)
            except Exception:
                pass

    async def trigger_transcription() -> None:
        try:
            new_segments = await run_incremental_transcription_step(session, flush_tail=False)
            if new_segments:
                await safe_send(
                    {
                        "type": "transcript_segments",
                        "segments": new_segments,
                        "full_text": session.full_text,
                        "duration_seconds": session.duration_seconds,
                        "language": session.language,
                    }
                )
            else:
                await safe_send(
                    {
                        "type": "progress",
                        "duration_seconds": session.duration_seconds,
                        "segments_count": len(session.segments),
                    }
                )
        except TranscriptionError as exc:
            await safe_send(
                {
                    "type": "error",
                    "message": str(exc),
                    "recoverable": True,
                }
            )
        except Exception:
            logger.exception("Unexpected error during live transcription step")
            await safe_send(
                {
                    "type": "error",
                    "message": "Incremental transcription encountered an error; audio recording continues.",
                    "recoverable": True,
                }
            )

    await safe_send(
        {
            "type": "ready",
            "session_id": session.session_id,
            "sample_rate": LIVE_SAMPLE_RATE,
            "status": session.status,
        }
    )

    try:
        while True:
            message = await websocket.receive()
            msg_type = message.get("type")
            if msg_type == "websocket.disconnect":
                break

            raw_bytes = message.get("bytes")
            if raw_bytes is not None:
                accepted, error_msg = append_audio_chunk(session, raw_bytes)
                if error_msg:
                    await safe_send(
                        {
                            "type": "error",
                            "message": error_msg,
                            "recoverable": False,
                        }
                    )
                    break

                if accepted and should_run_incremental_transcription(session):
                    if active_transcribe_task is None or active_transcribe_task.done():
                        active_transcribe_task = asyncio.create_task(trigger_transcription())
                continue

            raw_text = message.get("text")
            if raw_text is not None:
                try:
                    control = json.loads(raw_text)
                except json.JSONDecodeError:
                    continue

                action = control.get("type")
                if action == "pause" and session.status == "active":
                    session.status = "paused"
                    await safe_send({"type": "status", "status": "paused"})
                elif action == "resume" and session.status == "paused":
                    session.status = "active"
                    await safe_send({"type": "status", "status": "active"})
                elif action == "ping":
                    await safe_send({"type": "pong"})
    except WebSocketDisconnect:
        pass
    except Exception:
        logger.exception("Live WebSocket error for session %s", session.session_id)
    finally:
        if active_transcribe_task is not None and not active_transcribe_task.done():
            try:
                await asyncio.wait_for(active_transcribe_task, timeout=5.0)
            except Exception:
                active_transcribe_task.cancel()
        mark_session_disconnected(session)
