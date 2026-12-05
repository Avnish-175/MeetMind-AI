import logging
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Body, Depends, File, Form, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user
from app.database.dependencies import get_db
from app.models.meeting import Meeting
from app.models.transcript import MeetingTranscript
from app.models.user import User
from app.schemas.meeting import (
    IndexingStartResponse,
    IndexingStatusResponse,
    MeetingListResponse,
    MeetingMultimodalFusionResponse,
    MeetingResponse,
    MeetingVideoFramesResponse,
    MeetingVisualAnalysisResponse,
    MultimodalFusionStartResponse,
    MultimodalInsightResponse,
    TranscriptionStartResponse,
    VideoFrameExtractionRequest,
    VideoFrameExtractionStartResponse,
    VideoFrameResponse,
    VisualAnalysisStartResponse,
    VisualObservationResponse,
)
from app.schemas.meeting_analysis import MeetingAnalysisResponse
from app.schemas.transcript import MeetingTranscriptResponse
from app.services.analysis_orchestrator import (
    process_meeting_analysis_task,
    start_meeting_analysis_job,
)
from app.services.indexing_service import (
    get_meeting_indexing_status,
    process_meeting_indexing_task,
    start_meeting_indexing_job,
)
from app.services.meeting_analysis_service import get_meeting_analysis
from app.services.meeting_service import (
    create_meeting,
    delete_user_meeting,
    get_user_meeting,
    get_user_meeting_transcript,
    list_user_meetings,
    process_meeting_transcription_task,
    start_meeting_transcription,
)
from app.services.multimodal_fusion_service import (
    get_meeting_multimodal_fusion,
    get_meeting_multimodal_insight,
    process_multimodal_fusion_task,
    start_multimodal_fusion_job,
)
from app.services.video_frame_service import (
    get_meeting_video_frame_file,
    list_meeting_video_frames,
    process_video_frame_extraction_task,
    start_video_frame_extraction,
)
from app.services.visual_analysis_service import (
    get_meeting_visual_analysis,
    get_meeting_visual_observation,
    process_visual_analysis_task,
    start_visual_analysis_job,
)

router = APIRouter(prefix="/api/v1/meetings", tags=["Meetings"])
logger = logging.getLogger(__name__)


@router.post(
    "",
    response_model=MeetingResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_meeting(
    title: str = Form(...),
    description: str | None = Form(default=None),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Meeting:
    """Upload a meeting audio/video file and create a meeting record."""
    return await create_meeting(
        db=db,
        user_id=current_user.id,
        title=title,
        description=description,
        upload_file=file,
    )


@router.get(
    "",
    response_model=MeetingListResponse,
    status_code=status.HTTP_200_OK,
)
def list_meetings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MeetingListResponse:
    """List all meetings belonging to the authenticated user."""
    items = list_user_meetings(db=db, user_id=current_user.id)
    return MeetingListResponse(items=items, total=len(items))


@router.get(
    "/{meeting_id}",
    response_model=MeetingResponse,
    status_code=status.HTTP_200_OK,
)
def get_meeting(
    meeting_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Meeting:
    """Retrieve a single meeting belonging to the authenticated user."""
    return get_user_meeting(db=db, meeting_id=meeting_id, user_id=current_user.id)


@router.delete(
    "/{meeting_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_meeting(
    meeting_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Delete a meeting and its associated media file."""
    delete_user_meeting(db=db, meeting_id=meeting_id, user_id=current_user.id)


@router.post(
    "/{meeting_id}/transcribe",
    response_model=TranscriptionStartResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def transcribe_meeting(
    meeting_id: int,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TranscriptionStartResponse:
    """Start background audio extraction and local Whisper transcription for a meeting."""
    meeting = start_meeting_transcription(
        db=db,
        meeting_id=meeting_id,
        user_id=current_user.id,
    )
    background_tasks.add_task(process_meeting_transcription_task, meeting.id)
    logger.info(
        "Enqueued background transcription task for meeting ID=%d (requested by user ID=%d)",
        meeting.id,
        current_user.id,
    )
    return TranscriptionStartResponse(
        meeting_id=meeting.id,
        processing_status=meeting.processing_status,
        message="Meeting transcription started.",
    )


@router.get(
    "/{meeting_id}/transcript",
    response_model=MeetingTranscriptResponse,
    status_code=status.HTTP_200_OK,
)
def get_meeting_transcript(
    meeting_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MeetingTranscript:
    """Retrieve the transcript and timestamped segments for a meeting."""
    return get_user_meeting_transcript(
        db=db,
        meeting_id=meeting_id,
        user_id=current_user.id,
    )


@router.post(
    "/{meeting_id}/analyze",
    status_code=status.HTTP_202_ACCEPTED,
)
def analyze_meeting(
    meeting_id: int,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Start background meeting intelligence and contextual analysis using local NLP and Ollama."""
    analysis = start_meeting_analysis_job(
        db=db,
        meeting_id=meeting_id,
        user_id=current_user.id,
    )
    background_tasks.add_task(process_meeting_analysis_task, meeting_id)
    logger.info(
        "Enqueued background analysis task for meeting ID=%d (requested by user ID=%d)",
        meeting_id,
        current_user.id,
    )
    return {
        "meeting_id": meeting_id,
        "status": analysis.status,
        "message": "Meeting analysis job started successfully.",
    }


@router.get(
    "/{meeting_id}/analysis",
    response_model=MeetingAnalysisResponse,
    status_code=status.HTTP_200_OK,
)
def get_meeting_analysis_endpoint(
    meeting_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Any:
    """Retrieve structured meeting analysis, summaries, action items, and insights."""
    return get_meeting_analysis(
        db=db,
        meeting_id=meeting_id,
        user_id=current_user.id,
    )


@router.post(
    "/{meeting_id}/index",
    response_model=IndexingStartResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def index_meeting_embeddings(
    meeting_id: int,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> IndexingStartResponse:
    """Start background transcript chunking and vector embedding indexing for a meeting."""
    meeting = start_meeting_indexing_job(
        db=db,
        meeting_id=meeting_id,
        user_id=current_user.id,
    )
    background_tasks.add_task(process_meeting_indexing_task, meeting.id)
    logger.info(
        "Enqueued background indexing task for meeting ID=%d (requested by user ID=%d)",
        meeting.id,
        current_user.id,
    )
    return IndexingStartResponse(
        meeting_id=meeting.id,
        embedding_status=meeting.embedding_status,
        message="Meeting embedding indexing started.",
    )


@router.get(
    "/{meeting_id}/index",
    response_model=IndexingStatusResponse,
    status_code=status.HTTP_200_OK,
)
def get_meeting_index_status(
    meeting_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Retrieve the current embedding indexing status and chunk count for a meeting."""
    return get_meeting_indexing_status(
        db=db,
        meeting_id=meeting_id,
        user_id=current_user.id,
    )


@router.post(
    "/{meeting_id}/frames/extract",
    response_model=VideoFrameExtractionStartResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def extract_meeting_frames(
    meeting_id: int,
    background_tasks: BackgroundTasks,
    payload: VideoFrameExtractionRequest | None = Body(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VideoFrameExtractionStartResponse:
    """Start background FFmpeg frame extraction for an uploaded video meeting."""
    meeting = start_video_frame_extraction(
        db=db,
        meeting_id=meeting_id,
        user_id=current_user.id,
    )
    interval_seconds = payload.interval_seconds if payload else None
    max_frames = payload.max_frames if payload else None
    background_tasks.add_task(
        process_video_frame_extraction_task,
        meeting.id,
        interval_seconds,
        max_frames,
    )
    logger.info(
        "Enqueued background video frame extraction for meeting ID=%d (requested by user ID=%d)",
        meeting.id,
        current_user.id,
    )
    return VideoFrameExtractionStartResponse(
        meeting_id=meeting.id,
        video_processing_status=meeting.video_processing_status,
        message="Video frame extraction started.",
    )


@router.get(
    "/{meeting_id}/frames",
    response_model=MeetingVideoFramesResponse,
    status_code=status.HTTP_200_OK,
)
def get_meeting_frames(
    meeting_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MeetingVideoFramesResponse:
    """Retrieve video processing status and extracted frame metadata for a meeting."""
    meeting, frames = list_meeting_video_frames(
        db=db,
        meeting_id=meeting_id,
        user_id=current_user.id,
    )
    return MeetingVideoFramesResponse(
        meeting_id=meeting.id,
        video_processing_status=meeting.video_processing_status,
        video_processing_error=meeting.video_processing_error,
        frames_extracted_at=meeting.frames_extracted_at,
        frames=[VideoFrameResponse.model_validate(f) for f in frames],
        total=len(frames),
    )


@router.get(
    "/{meeting_id}/frames/{frame_id}/image",
    status_code=status.HTTP_200_OK,
)
def get_meeting_frame_image(
    meeting_id: int,
    frame_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    """Serve an extracted video frame image belonging to the authenticated user."""
    frame_path = get_meeting_video_frame_file(
        db=db,
        meeting_id=meeting_id,
        frame_id=frame_id,
        user_id=current_user.id,
    )
    return FileResponse(path=frame_path, media_type="image/jpeg")


@router.post(
    "/{meeting_id}/visual-analysis",
    response_model=VisualAnalysisStartResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def start_meeting_visual_analysis(
    meeting_id: int,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VisualAnalysisStartResponse:
    """Start background local vision-language analysis of extracted meeting frames."""
    meeting = start_visual_analysis_job(
        db=db,
        meeting_id=meeting_id,
        user_id=current_user.id,
    )
    background_tasks.add_task(process_visual_analysis_task, meeting.id)
    logger.info(
        "Enqueued background visual analysis for meeting ID=%d (requested by user ID=%d)",
        meeting.id,
        current_user.id,
    )
    return VisualAnalysisStartResponse(
        meeting_id=meeting.id,
        visual_analysis_status=meeting.visual_analysis_status,
        visual_frames_total=meeting.visual_frames_total,
        message="Visual meeting analysis started.",
    )


@router.get(
    "/{meeting_id}/visual-analysis",
    response_model=MeetingVisualAnalysisResponse,
    status_code=status.HTTP_200_OK,
)
def get_visual_analysis(
    meeting_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MeetingVisualAnalysisResponse:
    """Retrieve visual analysis status, progress, and timestamped observations."""
    meeting, observations = get_meeting_visual_analysis(
        db=db,
        meeting_id=meeting_id,
        user_id=current_user.id,
    )
    return MeetingVisualAnalysisResponse(
        meeting_id=meeting.id,
        visual_analysis_status=meeting.visual_analysis_status,
        visual_analysis_error=meeting.visual_analysis_error,
        visual_frames_total=meeting.visual_frames_total,
        visual_frames_processed=meeting.visual_frames_processed,
        visual_analyzed_at=meeting.visual_analyzed_at,
        observations=[VisualObservationResponse.model_validate(o) for o in observations],
        total=len(observations),
    )


@router.get(
    "/{meeting_id}/visual-analysis/observations/{observation_id}",
    response_model=VisualObservationResponse,
    status_code=status.HTTP_200_OK,
)
def get_single_visual_observation(
    meeting_id: int,
    observation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VisualObservationResponse:
    """Retrieve a single timestamped visual observation belonging to the authenticated user."""
    obs = get_meeting_visual_observation(
        db=db,
        meeting_id=meeting_id,
        observation_id=observation_id,
        user_id=current_user.id,
    )
    return VisualObservationResponse.model_validate(obs)


@router.post(
    "/{meeting_id}/multimodal-fusion",
    response_model=MultimodalFusionStartResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def start_meeting_multimodal_fusion(
    meeting_id: int,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MultimodalFusionStartResponse:
    """Start background chronological audio+video fusion for a meeting."""
    meeting = start_multimodal_fusion_job(
        db=db,
        meeting_id=meeting_id,
        user_id=current_user.id,
    )
    background_tasks.add_task(process_multimodal_fusion_task, meeting.id)
    logger.info(
        "Enqueued background multimodal fusion for meeting ID=%d (requested by user ID=%d)",
        meeting.id,
        current_user.id,
    )
    return MultimodalFusionStartResponse(
        meeting_id=meeting.id,
        fusion_status=meeting.fusion_status,
        fusion_windows_total=meeting.fusion_windows_total,
        message="Multimodal audio+video fusion started.",
    )


@router.get(
    "/{meeting_id}/multimodal-fusion",
    response_model=MeetingMultimodalFusionResponse,
    status_code=status.HTTP_200_OK,
)
def get_multimodal_fusion(
    meeting_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MeetingMultimodalFusionResponse:
    """Retrieve multimodal fusion status, progress, and chronological fused insights."""
    meeting, insights = get_meeting_multimodal_fusion(
        db=db,
        meeting_id=meeting_id,
        user_id=current_user.id,
    )
    return MeetingMultimodalFusionResponse(
        meeting_id=meeting.id,
        fusion_status=meeting.fusion_status,
        fusion_error=meeting.fusion_error,
        fusion_windows_total=meeting.fusion_windows_total,
        fusion_windows_processed=meeting.fusion_windows_processed,
        fusion_completed_at=meeting.fusion_completed_at,
        insights=[MultimodalInsightResponse.model_validate(i) for i in insights],
        total=len(insights),
    )


@router.get(
    "/{meeting_id}/multimodal-fusion/insights/{insight_id}",
    response_model=MultimodalInsightResponse,
    status_code=status.HTTP_200_OK,
)
def get_single_multimodal_insight(
    meeting_id: int,
    insight_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MultimodalInsightResponse:
    """Retrieve a single multimodal insight belonging to the authenticated user."""
    insight = get_meeting_multimodal_insight(
        db=db,
        meeting_id=meeting_id,
        insight_id=insight_id,
        user_id=current_user.id,
    )
    return MultimodalInsightResponse.model_validate(insight)
