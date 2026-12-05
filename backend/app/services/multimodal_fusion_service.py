import asyncio
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import logging
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.ai.llm_service import (
    LLMServiceError,
    _clean_json_output,
    generate_ollama_chat_completion,
)
from app.core.config import settings
from app.database.session import SessionLocal
from app.models.meeting import Meeting
from app.models.meeting_multimodal_insight import MeetingMultimodalInsight
from app.models.meeting_visual_observation import MeetingVisualObservation
from app.models.transcript import MeetingTranscript
from app.services.analysis_orchestrator import _extract_usable_segments
from app.services.meeting_service import get_user_meeting

logger = logging.getLogger(__name__)

# Serialize local LLM fusion jobs to protect 8 GB RAM / RTX 2050 VRAM
_FUSION_INFERENCE_LOCK = asyncio.Lock()

ALLOWED_FUSION_CATEGORIES = {
    "diagram_explanation",
    "slide_discussion",
    "decision_context",
    "agenda_alignment",
    "audio_visual_mismatch",
    "audio_only_key_point",
    "visual_only_context",
    "general_observation",
}

FUSION_SYSTEM_PROMPT = """You are a precise multimodal meeting analyst for MeetMind AI.
You will receive chronological timestamped transcript segments (audio) and/or timestamped visual observations (video frames) from a meeting window.

Rules:
1. Ground every insight strictly in the provided transcript segments and/or visual observations.
2. NEVER invent spoken words, slide text, decisions, or audio-visual connections unsupported by the evidence.
3. Do NOT force an audio-visual connection if the spoken content and visual observations are unrelated; output separate audio-only or visual-only insights when appropriate.
4. Clearly separate directly observed facts (`observed_facts`) from your analytical synthesis (`model_interpretation`).
5. Cite exact integer IDs from the provided `audio_segment_ids` and `visual_observation_ids`.
6. Return strictly valid JSON with this schema:
{
  "insights": [
    {
      "insight": "Clear, concise statement summarizing the insight.",
      "category": "diagram_explanation | slide_discussion | decision_context | agenda_alignment | audio_visual_mismatch | audio_only_key_point | visual_only_context | general_observation",
      "audio_segment_ids": [1, 2],
      "visual_observation_ids": [5],
      "observed_facts": "What was literally stated in audio and/or literally seen in the frame.",
      "model_interpretation": "How the evidence connects, or empty string if purely observational."
    }
  ]
}"""


@dataclass(frozen=True)
class FusionWindow:
    """A chronological slice of aligned transcript segments and visual observations."""

    index: int
    start_seconds: float
    end_seconds: float
    segments: list[dict[str, Any]]
    observations: list[MeetingVisualObservation]


def _load_usable_source_data(
    db: Session,
    meeting_id: int,
    user_id: int,
) -> tuple[list[dict[str, Any]], list[MeetingVisualObservation]]:
    """Load validated transcript segments and completed visual observations for a meeting."""
    transcript = db.scalar(
        select(MeetingTranscript).where(MeetingTranscript.meeting_id == meeting_id)
    )
    segments = (
        _extract_usable_segments(transcript.segments)
        if transcript is not None and transcript.full_text.strip()
        else []
    )
    segments.sort(key=lambda s: (float(s["start"]), int(s["id"])))

    observations = list(
        db.scalars(
            select(MeetingVisualObservation)
            .where(
                MeetingVisualObservation.meeting_id == meeting_id,
                MeetingVisualObservation.user_id == user_id,
                MeetingVisualObservation.analysis_status == "completed",
            )
            .order_by(
                MeetingVisualObservation.timestamp_seconds.asc(),
                MeetingVisualObservation.id.asc(),
            )
        ).all()
    )
    return segments, observations


def _distance_to_interval(t: float, start: float, end: float) -> float:
    """Return 0.0 if t is inside [start, end], else distance to the nearest endpoint."""
    if start <= t <= end:
        return 0.0
    if t < start:
        return start - t
    return t - end


def _build_fusion_windows(
    segments: list[dict[str, Any]],
    observations: list[MeetingVisualObservation],
) -> list[FusionWindow]:
    """Partition transcript segments and visual observations into chronological context windows.

    Guarantees:
    - 100% of usable transcript segments and completed visual observations are included.
    - Each observation within FUSION_SYNC_TOLERANCE_SECONDS of an audio window is aligned
      deterministically to its single closest audio window (no cross-window duplication).
    - Observations outside audio tolerance (or in video-only meetings) are preserved in
      chronological visual-only windows.
    - No window exceeds FUSION_MAX_SEGMENTS_PER_WINDOW or FUSION_MAX_OBSERVATIONS_PER_WINDOW.
    """
    if not segments and not observations:
        return []

    window_size = max(15.0, float(settings.FUSION_WINDOW_SECONDS))
    tolerance = max(0.0, float(settings.FUSION_SYNC_TOLERANCE_SECONDS))
    max_segs = max(1, int(settings.FUSION_MAX_SEGMENTS_PER_WINDOW))
    max_obs = max(1, int(settings.FUSION_MAX_OBSERVATIONS_PER_WINDOW))

    sorted_segments = sorted(segments, key=lambda s: (float(s["start"]), int(s["id"])))
    sorted_obs = sorted(
        observations,
        key=lambda o: (float(o.timestamp_seconds), o.id),
    )

    # Step 1: Group transcript segments into chronological windows capped at max_segs
    seg_chunks: list[tuple[float, float, list[dict[str, Any]]]] = []
    if sorted_segments:
        min_seg_t = float(sorted_segments[0]["start"])
        bucket_end = min_seg_t + window_size
        current_bucket: list[dict[str, Any]] = []

        for seg in sorted_segments:
            seg_start = float(seg["start"])
            if seg_start >= bucket_end and current_bucket:
                for i in range(0, len(current_bucket), max_segs):
                    chunk = current_bucket[i : i + max_segs]
                    c_start = min(float(s["start"]) for s in chunk)
                    c_end = max(c_start, max(float(s["end"]) for s in chunk))
                    seg_chunks.append((c_start, c_end, chunk))
                current_bucket = []
                while seg_start >= bucket_end:
                    bucket_end += window_size
            current_bucket.append(seg)

        if current_bucket:
            for i in range(0, len(current_bucket), max_segs):
                chunk = current_bucket[i : i + max_segs]
                c_start = min(float(s["start"]) for s in chunk)
                c_end = max(c_start, max(float(s["end"]) for s in chunk))
                seg_chunks.append((c_start, c_end, chunk))

    # Step 2: Deterministically assign each visual observation to its closest audio window
    # within tolerance, or mark it as unaligned (visual-only).
    aligned_obs_by_chunk: list[list[MeetingVisualObservation]] = [
        [] for _ in range(len(seg_chunks))
    ]
    unaligned_obs: list[MeetingVisualObservation] = []

    for obs in sorted_obs:
        t_obs = float(obs.timestamp_seconds)
        best_idx: int | None = None
        best_dist: float | None = None

        for idx, (c_start, c_end, _) in enumerate(seg_chunks):
            if (c_start - tolerance) <= t_obs <= (c_end + tolerance):
                dist = _distance_to_interval(t_obs, c_start, c_end)
                if best_dist is None or dist < best_dist:
                    best_dist = dist
                    best_idx = idx

        if best_idx is not None:
            aligned_obs_by_chunk[best_idx].append(obs)
        else:
            unaligned_obs.append(obs)

    # Step 3: Build final windows, splitting any oversized observation lists without truncation
    raw_windows: list[tuple[float, float, list[dict[str, Any]], list[MeetingVisualObservation]]] = []

    for idx, (c_start, c_end, seg_chunk) in enumerate(seg_chunks):
        chunk_obs = aligned_obs_by_chunk[idx]
        if len(chunk_obs) <= max_obs:
            raw_windows.append((c_start, c_end, seg_chunk, chunk_obs))
        else:
            obs_splits = [
                chunk_obs[i : i + max_obs] for i in range(0, len(chunk_obs), max_obs)
            ]
            # Pair the first observation slice with the audio segments; emit remaining slices
            # as additional chronological windows so no observation or segment is duplicated or lost.
            raw_windows.append((c_start, c_end, seg_chunk, obs_splits[0]))
            for extra_obs in obs_splits[1:]:
                o_start = min(float(o.timestamp_seconds) for o in extra_obs)
                o_end = max(o_start, max(float(o.timestamp_seconds) for o in extra_obs))
                raw_windows.append((o_start, o_end, [], extra_obs))

    # Step 4: Partition unaligned (visual-only) observations into chronological windows
    if unaligned_obs:
        min_obs_t = float(unaligned_obs[0].timestamp_seconds)
        obs_bucket_end = min_obs_t + window_size
        obs_bucket: list[MeetingVisualObservation] = []

        for obs in unaligned_obs:
            t_obs = float(obs.timestamp_seconds)
            if t_obs >= obs_bucket_end and obs_bucket:
                for i in range(0, len(obs_bucket), max_obs):
                    o_chunk = obs_bucket[i : i + max_obs]
                    o_start = min(float(o.timestamp_seconds) for o in o_chunk)
                    o_end = max(o_start, max(float(o.timestamp_seconds) for o in o_chunk))
                    raw_windows.append((o_start, o_end, [], o_chunk))
                obs_bucket = []
                while t_obs >= obs_bucket_end:
                    obs_bucket_end += window_size
            obs_bucket.append(obs)

        if obs_bucket:
            for i in range(0, len(obs_bucket), max_obs):
                o_chunk = obs_bucket[i : i + max_obs]
                o_start = min(float(o.timestamp_seconds) for o in o_chunk)
                o_end = max(o_start, max(float(o.timestamp_seconds) for o in o_chunk))
                raw_windows.append((o_start, o_end, [], o_chunk))

    # Step 5: Sort all windows chronologically and verify exact 1-to-1 coverage & size limits
    raw_windows.sort(key=lambda w: (w[0], w[1]))

    seg_counts: Counter[int] = Counter()
    obs_counts: Counter[int] = Counter()
    windows: list[FusionWindow] = []

    for idx, (w_start, w_end, w_segs, w_obs) in enumerate(raw_windows, start=1):
        if len(w_segs) > max_segs or len(w_obs) > max_obs:
            raise ValueError(
                f"Fusion window {idx} exceeded configured limits "
                f"(segs={len(w_segs)}/{max_segs}, obs={len(w_obs)}/{max_obs})."
            )
        for s in w_segs:
            seg_counts[int(s["id"])] += 1
        for o in w_obs:
            obs_counts[o.id] += 1
        windows.append(
            FusionWindow(
                index=idx,
                start_seconds=w_start,
                end_seconds=w_end,
                segments=w_segs,
                observations=w_obs,
            )
        )

    expected_seg_ids = {int(s["id"]) for s in sorted_segments}
    expected_obs_ids = {o.id for o in sorted_obs}

    missing_segs = sorted(expected_seg_ids - set(seg_counts))
    unexpected_segs = sorted(set(seg_counts) - expected_seg_ids)
    duplicate_segs = {sid: count for sid, count in sorted(seg_counts.items()) if count != 1}

    missing_obs = sorted(expected_obs_ids - set(obs_counts))
    unexpected_obs = sorted(set(obs_counts) - expected_obs_ids)
    duplicate_obs = {oid: count for oid, count in sorted(obs_counts.items()) if count != 1}

    if (
        missing_segs
        or unexpected_segs
        or duplicate_segs
        or missing_obs
        or unexpected_obs
        or duplicate_obs
    ):
        error_details = (
            f"Fusion window coverage validation failed: "
            f"segments(expected={len(expected_seg_ids)}, missing={missing_segs}, "
            f"unexpected={unexpected_segs}, non_unique={duplicate_segs}); "
            f"observations(expected={len(expected_obs_ids)}, missing={missing_obs}, "
            f"unexpected={unexpected_obs}, non_unique={duplicate_obs})."
        )
        logger.error(error_details)
        raise ValueError(error_details)

    logger.info(
        "Built %d fusion window(s) covering %d segment(s) and %d observation(s) "
        "(aligned=%d, visual_only=%d).",
        len(windows),
        len(seg_counts),
        len(obs_counts),
        len(sorted_obs) - len(unaligned_obs),
        len(unaligned_obs),
    )
    return windows


def _build_window_prompt(
    meeting_title: str,
    window: FusionWindow,
    total_windows: int,
) -> tuple[str, str]:
    """Build text-only chronological prompt for a single fusion window."""
    audio_lines = []
    for seg in window.segments:
        audio_lines.append(
            f"[Audio Segment ID={int(seg['id'])} | {float(seg['start']):.2f}s - {float(seg['end']):.2f}s]: "
            f"{str(seg['text']).strip()}"
        )

    visual_lines = []
    for obs in window.observations:
        details = obs.visual_details or {}
        content_type = details.get("content_type", "other")
        elements = details.get("visible_elements") or []
        elem_str = f" | Visible elements: {', '.join(str(e) for e in elements)}" if elements else ""
        visual_lines.append(
            f"[Visual Observation ID={obs.id} | Frame ID={obs.source_frame_id} | "
            f"{obs.timestamp_seconds:.2f}s | Type={content_type}]: {obs.observation}{elem_str}"
        )

    audio_block = "\n".join(audio_lines) if audio_lines else "(No spoken transcript segments in this window.)"
    visual_block = "\n".join(visual_lines) if visual_lines else "(No visual observations in this window.)"

    user_prompt = (
        f"Meeting Title: {meeting_title}\n"
        f"Time Window {window.index}/{total_windows}: {window.start_seconds:.2f}s to {window.end_seconds:.2f}s\n\n"
        f"--- TRANSCRIPT SEGMENTS (AUDIO) ---\n{audio_block}\n\n"
        f"--- VISUAL OBSERVATIONS (VIDEO FRAMES) ---\n{visual_block}\n\n"
        "Generate evidence-grounded multimodal (or single-modality when appropriate) insights for this window as JSON."
    )
    return FUSION_SYSTEM_PROMPT, user_prompt


def _parse_and_validate_window_insights(
    raw_output: str,
    valid_segments_by_id: dict[int, dict[str, Any]],
    valid_obs_by_id: dict[int, MeetingVisualObservation],
    model_name: str,
) -> list[dict[str, Any]]:
    """Parse LLM JSON and strictly validate all referenced audio/visual evidence IDs."""
    cleaned = _clean_json_output(raw_output)
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise LLMServiceError(f"Invalid JSON from multimodal fusion model: {exc}") from exc

    if not isinstance(parsed, dict) or not isinstance(parsed.get("insights"), list):
        raise LLMServiceError("Fusion output JSON must contain an 'insights' list.")

    validated: list[dict[str, Any]] = []
    for item in parsed["insights"]:
        if not isinstance(item, dict):
            continue

        insight_text = str(item.get("insight") or "").strip()
        if not insight_text:
            continue

        raw_category = str(item.get("category") or "general_observation").strip().lower()
        category = raw_category if raw_category in ALLOWED_FUSION_CATEGORIES else "general_observation"

        raw_audio_ids = item.get("audio_segment_ids") or []
        audio_ids: list[int] = []
        if isinstance(raw_audio_ids, list):
            for rid in raw_audio_ids:
                if isinstance(rid, bool):
                    continue
                try:
                    sid = int(rid)
                except (TypeError, ValueError):
                    continue
                if sid in valid_segments_by_id and sid not in audio_ids:
                    audio_ids.append(sid)

        raw_visual_ids = item.get("visual_observation_ids") or []
        visual_ids: list[int] = []
        if isinstance(raw_visual_ids, list):
            for rid in raw_visual_ids:
                if isinstance(rid, bool):
                    continue
                try:
                    oid = int(rid)
                except (TypeError, ValueError):
                    continue
                if oid in valid_obs_by_id and oid not in visual_ids:
                    visual_ids.append(oid)

        # Discard ungrounded insights that cite neither valid audio nor valid visual evidence
        if not audio_ids and not visual_ids:
            continue

        timestamps_start: list[float] = []
        timestamps_end: list[float] = []
        audio_timestamps: list[dict[str, Any]] = []
        for sid in audio_ids:
            seg = valid_segments_by_id[sid]
            s_start = float(seg["start"])
            s_end = float(seg["end"])
            timestamps_start.append(s_start)
            timestamps_end.append(s_end)
            audio_timestamps.append({"segment_id": sid, "start": s_start, "end": s_end})

        visual_timestamps: list[dict[str, Any]] = []
        source_frame_ids: list[int] = []
        for oid in visual_ids:
            obs = valid_obs_by_id[oid]
            t_obs = float(obs.timestamp_seconds)
            timestamps_start.append(t_obs)
            timestamps_end.append(t_obs)
            visual_timestamps.append(
                {
                    "observation_id": oid,
                    "source_frame_id": obs.source_frame_id,
                    "timestamp": t_obs,
                }
            )
            if obs.source_frame_id not in source_frame_ids:
                source_frame_ids.append(obs.source_frame_id)

        ts_start = min(timestamps_start)
        ts_end = max(ts_start, max(timestamps_end))

        if audio_ids and visual_ids:
            modality = "both"
        elif audio_ids:
            modality = "audio_only"
        else:
            modality = "visual_only"

        observed_facts = str(item.get("observed_facts") or "").strip()
        model_interpretation = str(item.get("model_interpretation") or "").strip()

        validated.append(
            {
                "timestamp_start": round(ts_start, 2),
                "timestamp_end": round(ts_end, 2),
                "insight": insight_text[:2000],
                "category": category,
                "audio_segment_ids": audio_ids,
                "visual_observation_ids": visual_ids,
                "evidence_summary": {
                    "modality": modality,
                    "observed_facts": observed_facts[:1000],
                    "model_interpretation": model_interpretation[:1000],
                    "audio_timestamps": audio_timestamps,
                    "visual_timestamps": visual_timestamps,
                    "source_frame_ids": source_frame_ids,
                    "model_name": model_name,
                },
            }
        )

    return validated


def start_multimodal_fusion_job(
    db: Session,
    meeting_id: int,
    user_id: int,
) -> Meeting:
    """Validate ownership, lock meeting, verify source data, and mark fusion processing."""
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

    if meeting.fusion_status in ("pending", "processing"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Multimodal fusion is already in progress for this meeting.",
        )

    segments, observations = _load_usable_source_data(db, meeting.id, user_id)
    if not segments and not observations:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Cannot run multimodal fusion: neither usable transcript segments "
                "nor completed visual observations are available."
            ),
        )

    windows = _build_fusion_windows(segments, observations)
    meeting.fusion_status = "processing"
    meeting.fusion_error = None
    meeting.fusion_windows_total = len(windows)
    meeting.fusion_windows_processed = 0

    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to initialize multimodal fusion status.",
        ) from exc

    db.refresh(meeting)
    return meeting


async def process_multimodal_fusion_task(meeting_id: int) -> None:
    """Run chronological audio+video fusion sequentially with strict evidence validation."""
    async with _FUSION_INFERENCE_LOCK:
        db = SessionLocal()
        try:
            meeting = db.scalar(select(Meeting).where(Meeting.id == meeting_id))
            if meeting is None:
                logger.warning("Multimodal fusion skipped: meeting ID=%d not found.", meeting_id)
                return

            segments, observations = _load_usable_source_data(db, meeting.id, meeting.user_id)
            windows = _build_fusion_windows(segments, observations)
            if not windows:
                _mark_fusion_failed(
                    db,
                    meeting_id,
                    "No usable transcript segments or completed visual observations available.",
                )
                return

            valid_segments_by_id = {int(s["id"]): s for s in segments}
            valid_obs_by_id = {obs.id: obs for obs in observations}

            meeting.fusion_windows_total = len(windows)
            meeting.fusion_windows_processed = 0
            db.commit()

            collected_insights: list[dict[str, Any]] = []
            failed_windows = 0
            last_window_error: str | None = None
            total_windows = len(windows)

            for window in windows:
                current_meeting = db.scalar(select(Meeting).where(Meeting.id == meeting_id))
                if current_meeting is None:
                    logger.info("Meeting ID=%d deleted during multimodal fusion; stopping.", meeting_id)
                    return

                try:
                    sys_prompt, usr_prompt = _build_window_prompt(
                        meeting_title=current_meeting.title,
                        window=window,
                        total_windows=total_windows,
                    )
                    raw_output = await generate_ollama_chat_completion(
                        system_prompt=sys_prompt,
                        user_prompt=usr_prompt,
                    )
                    window_insights = _parse_and_validate_window_insights(
                        raw_output=raw_output,
                        valid_segments_by_id=valid_segments_by_id,
                        valid_obs_by_id=valid_obs_by_id,
                        model_name=settings.OLLAMA_MODEL,
                    )
                    collected_insights.extend(window_insights)
                except LLMServiceError as exc:
                    failed_windows += 1
                    last_window_error = str(exc)
                    logger.warning(
                        "Multimodal fusion window %d/%d failed for meeting ID=%d: %s",
                        window.index,
                        total_windows,
                        meeting_id,
                        exc,
                    )
                except Exception as exc:
                    failed_windows += 1
                    last_window_error = f"Unexpected window error: {exc}"
                    logger.exception(
                        "Unexpected error in multimodal fusion window %d/%d for meeting ID=%d",
                        window.index,
                        total_windows,
                        meeting_id,
                    )

                current_meeting.fusion_windows_processed = window.index
                db.commit()

            final_meeting = db.scalar(select(Meeting).where(Meeting.id == meeting_id))
            if final_meeting is None:
                return

            if failed_windows == total_windows:
                final_meeting.fusion_status = "failed"
                final_meeting.fusion_error = (
                    last_window_error or "All multimodal fusion windows failed."
                )[:1000]
                db.commit()
                return

            # Sort chronologically and replace prior insights atomically
            collected_insights.sort(key=lambda item: (item["timestamp_start"], item["timestamp_end"]))
            db.execute(
                delete(MeetingMultimodalInsight).where(
                    MeetingMultimodalInsight.meeting_id == meeting_id
                )
            )
            for item in collected_insights:
                db.add(
                    MeetingMultimodalInsight(
                        meeting_id=meeting_id,
                        user_id=final_meeting.user_id,
                        timestamp_start=item["timestamp_start"],
                        timestamp_end=item["timestamp_end"],
                        insight=item["insight"],
                        category=item["category"],
                        audio_segment_ids=item["audio_segment_ids"],
                        visual_observation_ids=item["visual_observation_ids"],
                        evidence_summary=item["evidence_summary"],
                    )
                )

            final_meeting.fusion_status = "completed"
            final_meeting.fusion_completed_at = datetime.now(timezone.utc)
            if failed_windows > 0:
                final_meeting.fusion_error = (
                    f"{failed_windows} of {total_windows} window(s) failed during fusion."
                )
            else:
                final_meeting.fusion_error = None
            db.commit()

        except Exception as exc:
            db.rollback()
            logger.exception("Unexpected error during multimodal fusion for meeting ID=%d", meeting_id)
            _mark_fusion_failed(db, meeting_id, f"Unexpected error: {exc}")
        finally:
            db.close()


def _mark_fusion_failed(db: Session, meeting_id: int, error_message: str) -> None:
    """Persist failed multimodal fusion status safely."""
    try:
        meeting = db.scalar(select(Meeting).where(Meeting.id == meeting_id))
        if meeting is not None:
            meeting.fusion_status = "failed"
            meeting.fusion_error = error_message[:1000]
            db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Failed to persist multimodal fusion failure for meeting ID=%d", meeting_id)


def get_meeting_multimodal_fusion(
    db: Session,
    meeting_id: int,
    user_id: int,
) -> tuple[Meeting, list[MeetingMultimodalInsight]]:
    """Return the user's meeting and ordered chronological multimodal insights."""
    meeting = get_user_meeting(db=db, meeting_id=meeting_id, user_id=user_id)
    stmt = (
        select(MeetingMultimodalInsight)
        .where(
            MeetingMultimodalInsight.meeting_id == meeting.id,
            MeetingMultimodalInsight.user_id == user_id,
        )
        .order_by(
            MeetingMultimodalInsight.timestamp_start.asc(),
            MeetingMultimodalInsight.id.asc(),
        )
    )
    insights = list(db.scalars(stmt).all())
    return meeting, insights


def get_meeting_multimodal_insight(
    db: Session,
    meeting_id: int,
    insight_id: int,
    user_id: int,
) -> MeetingMultimodalInsight:
    """Return a single multimodal insight owned by `user_id`."""
    stmt = select(MeetingMultimodalInsight).where(
        MeetingMultimodalInsight.id == insight_id,
        MeetingMultimodalInsight.meeting_id == meeting_id,
        MeetingMultimodalInsight.user_id == user_id,
    )
    insight = db.scalar(stmt)
    if insight is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Multimodal insight not found.",
        )
    return insight
