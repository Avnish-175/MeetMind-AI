import logging
import re
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.embedding_service import EmbeddingServiceError, generate_embedding
from app.ai.llm_service import (
    LLMServiceError,
    OllamaConnectionError,
    OllamaModelNotFoundError,
    generate_chat_response,
)
from app.ai.prompts import RAG_CHAT_SYSTEM_PROMPT, build_rag_context_prompt
from app.core.config import settings
from app.models.meeting import Meeting
from app.models.meeting_multimodal_insight import MeetingMultimodalInsight
from app.models.meeting_video_frame import MeetingVideoFrame
from app.models.meeting_visual_observation import MeetingVisualObservation
from app.models.transcript import MeetingTranscript
from app.services.vector_store_service import VectorStoreError, search_similar_embeddings

logger = logging.getLogger(__name__)

_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "did", "do", "does",
    "for", "from", "how", "in", "is", "it", "of", "on", "or", "that", "the",
    "this", "to", "was", "were", "what", "when", "where", "which", "who", "why",
    "with", "about", "meeting", "explain", "tell", "me", "show", "shown",
}


def _tokenize_query(text: str) -> set[str]:
    """Extract normalized non-stopword tokens for lightweight relevance scoring."""
    tokens = re.findall(r"[a-z0-9]{2,}", text.lower())
    return {t for t in tokens if t not in _STOPWORDS}


def _keyword_overlap_score(query_tokens: set[str], candidate_text: str) -> float:
    """Compute normalized token overlap score in [0.0, 1.0]."""
    if not query_tokens or not candidate_text:
        return 0.0
    cand_tokens = set(re.findall(r"[a-z0-9]{2,}", candidate_text.lower()))
    if not cand_tokens:
        return 0.0
    overlap = len(query_tokens & cand_tokens)
    return round(overlap / len(query_tokens), 4)


def _retrieve_visual_evidence(
    db: Session,
    user_id: int,
    question: str,
    meeting_id: int | None,
    limit: int,
) -> list[dict[str, Any]]:
    """Retrieve user-scoped completed visual observations ranked by query relevance."""
    if limit <= 0:
        return []

    stmt = (
        select(MeetingVisualObservation, MeetingVideoFrame.id)
        .join(
            MeetingVideoFrame,
            (MeetingVideoFrame.id == MeetingVisualObservation.source_frame_id)
            & (MeetingVideoFrame.meeting_id == MeetingVisualObservation.meeting_id)
            & (MeetingVideoFrame.user_id == user_id),
        )
        .where(
            MeetingVisualObservation.user_id == user_id,
            MeetingVisualObservation.analysis_status == "completed",
        )
        .order_by(
            MeetingVisualObservation.timestamp_seconds.asc(),
            MeetingVisualObservation.id.asc(),
        )
    )
    if meeting_id is not None:
        stmt = stmt.where(MeetingVisualObservation.meeting_id == meeting_id)
    else:
        stmt = stmt.limit(100)

    rows = db.execute(stmt).all()
    if not rows:
        return []

    query_tokens = _tokenize_query(question)
    scored: list[tuple[float, MeetingVisualObservation, int]] = []
    for obs, verified_frame_id in rows:
        details = obs.visual_details or {}
        elements = " ".join(str(e) for e in (details.get("visible_elements") or []))
        c_type = str(details.get("content_type") or "")
        searchable = f"{obs.observation} {elements} {c_type}"
        score = _keyword_overlap_score(query_tokens, searchable)
        scored.append((score, obs, verified_frame_id))

    matched = [item for item in scored if item[0] > 0]
    if matched:
        matched.sort(key=lambda x: (-x[0], x[1].timestamp_seconds, x[1].id))
        selected = matched[:limit]
    elif meeting_id is not None:
        # For single-meeting queries, include chronological visual observations as fallback context
        selected = [(0.15, obs, fid) for _, obs, fid in scored[:limit]]
    else:
        return []

    results: list[dict[str, Any]] = []
    for score, obs, verified_frame_id in selected:
        details = obs.visual_details or {}
        elements = details.get("visible_elements") or []
        uncertain = details.get("uncertain_interpretations") or []
        content_parts = [obs.observation.strip()]
        if elements:
            content_parts.append(f"Visible elements: {', '.join(str(e) for e in elements)}")
        if uncertain:
            content_parts.append(f"Uncertain: {', '.join(str(u) for u in uncertain)}")
        content = " | ".join(content_parts)

        results.append(
            {
                "evidence_type": "visual",
                "meeting_id": obs.meeting_id,
                "start_time": float(obs.timestamp_seconds),
                "end_time": float(obs.timestamp_seconds),
                "visual_observation_id": obs.id,
                "source_frame_id": verified_frame_id,
                "category": str(details.get("content_type") or "other"),
                "content": content,
                "similarity_score": round(float(score), 4),
            }
        )
    return results


def _retrieve_multimodal_evidence(
    db: Session,
    user_id: int,
    question: str,
    meeting_id: int | None,
    limit: int,
) -> list[dict[str, Any]]:
    """Retrieve user-scoped multimodal fusion insights ranked by query relevance."""
    if limit <= 0:
        return []

    stmt = (
        select(MeetingMultimodalInsight)
        .where(MeetingMultimodalInsight.user_id == user_id)
        .order_by(
            MeetingMultimodalInsight.timestamp_start.asc(),
            MeetingMultimodalInsight.id.asc(),
        )
    )
    if meeting_id is not None:
        stmt = stmt.where(MeetingMultimodalInsight.meeting_id == meeting_id)
    else:
        stmt = stmt.limit(100)

    rows = list(db.scalars(stmt).all())
    if not rows:
        return []

    query_tokens = _tokenize_query(question)
    scored: list[tuple[float, MeetingMultimodalInsight]] = []
    for ins in rows:
        summary = ins.evidence_summary or {}
        facts = str(summary.get("observed_facts") or "")
        interp = str(summary.get("model_interpretation") or "")
        searchable = f"{ins.insight} {ins.category} {facts} {interp}"
        score = _keyword_overlap_score(query_tokens, searchable)
        scored.append((score, ins))

    matched = [item for item in scored if item[0] > 0]
    if matched:
        matched.sort(key=lambda x: (-x[0], x[1].timestamp_start, x[1].id))
        selected = matched[:limit]
    elif meeting_id is not None:
        selected = [(0.15, ins) for _, ins in scored[:limit]]
    else:
        return []

    target_meeting_ids = {ins.meeting_id for _, ins in selected}

    # Preload valid transcript segment IDs per meeting
    valid_seg_ids_by_meeting: dict[int, set[int]] = {}
    transcripts = db.scalars(
        select(MeetingTranscript).where(MeetingTranscript.meeting_id.in_(target_meeting_ids))
    ).all()
    for tr in transcripts:
        seg_ids: set[int] = set()
        if isinstance(tr.segments, list):
            for seg in tr.segments:
                if isinstance(seg, dict):
                    raw_id = seg.get("id")
                    if isinstance(raw_id, int) and not isinstance(raw_id, bool):
                        seg_ids.add(raw_id)
        valid_seg_ids_by_meeting[tr.meeting_id] = seg_ids

    # Preload valid completed visual observations and their verified MeetingVideoFrame IDs
    valid_obs_frame_by_meeting: dict[int, dict[int, int]] = {}
    obs_rows = db.execute(
        select(
            MeetingVisualObservation.meeting_id,
            MeetingVisualObservation.id,
            MeetingVideoFrame.id,
        )
        .join(
            MeetingVideoFrame,
            (MeetingVideoFrame.id == MeetingVisualObservation.source_frame_id)
            & (MeetingVideoFrame.meeting_id == MeetingVisualObservation.meeting_id)
            & (MeetingVideoFrame.user_id == user_id),
        )
        .where(
            MeetingVisualObservation.meeting_id.in_(target_meeting_ids),
            MeetingVisualObservation.user_id == user_id,
            MeetingVisualObservation.analysis_status == "completed",
        )
    ).all()
    for m_id, obs_id, frame_id in obs_rows:
        valid_obs_frame_by_meeting.setdefault(m_id, {})[obs_id] = frame_id

    results: list[dict[str, Any]] = []
    for score, ins in selected:
        m_id = ins.meeting_id
        allowed_segs = valid_seg_ids_by_meeting.get(m_id, set())
        allowed_obs_frames = valid_obs_frame_by_meeting.get(m_id, {})

        valid_audio_ids: list[int] = []
        for raw_sid in ins.audio_segment_ids or []:
            if isinstance(raw_sid, int) and not isinstance(raw_sid, bool):
                if raw_sid in allowed_segs and raw_sid not in valid_audio_ids:
                    valid_audio_ids.append(raw_sid)

        valid_visual_ids: list[int] = []
        valid_frame_ids: list[int] = []
        for raw_oid in ins.visual_observation_ids or []:
            if isinstance(raw_oid, int) and not isinstance(raw_oid, bool):
                if raw_oid in allowed_obs_frames and raw_oid not in valid_visual_ids:
                    valid_visual_ids.append(raw_oid)
                    fid = allowed_obs_frames[raw_oid]
                    if fid not in valid_frame_ids:
                        valid_frame_ids.append(fid)

        # Do not return ungrounded insights with no valid supporting evidence
        if not valid_audio_ids and not valid_visual_ids:
            continue

        summary = ins.evidence_summary or {}
        facts = str(summary.get("observed_facts") or "").strip()
        interp = str(summary.get("model_interpretation") or "").strip()
        content_parts = [ins.insight.strip()]
        if facts:
            content_parts.append(f"Observed facts: {facts}")
        if interp:
            content_parts.append(f"Interpretation: {interp}")
        content = " | ".join(content_parts)

        results.append(
            {
                "evidence_type": "multimodal",
                "meeting_id": m_id,
                "start_time": float(ins.timestamp_start),
                "end_time": float(ins.timestamp_end),
                "insight_id": ins.id,
                "category": ins.category,
                "audio_segment_ids": valid_audio_ids,
                "visual_observation_ids": valid_visual_ids,
                "source_frame_ids": valid_frame_ids,
                "content": content,
                "similarity_score": round(float(score), 4),
            }
        )
    return results


async def answer_meeting_question(
    db: Session,
    user_id: int,
    question: str,
    meeting_id: int | None = None,
    conversation_history: list[dict[str, str]] | None = None,
    top_k: int | None = None,
    min_similarity: float | None = None,
) -> dict[str, Any]:
    """Retrieve relevant meeting transcript chunks for `user_id` and generate a grounded answer."""
    if meeting_id is not None:
        meeting = (
            db.query(Meeting)
            .filter(Meeting.id == meeting_id, Meeting.user_id == user_id)
            .first()
        )
        if meeting is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Selected meeting not found.",
            )

    resolved_top_k = int(top_k if top_k is not None else settings.RAG_TOP_K)
    resolved_min_sim = float(
        min_similarity if min_similarity is not None else settings.RAG_MIN_SIMILARITY
    )

    try:
        query_vector = generate_embedding(question)
    except EmbeddingServiceError as exc:
        logger.error("Failed to generate query embedding for user %d: %s", user_id, exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Local embedding service unavailable: {exc}",
        )

    try:
        raw_results = search_similar_embeddings(
            db=db,
            query_embedding=query_vector,
            user_id=user_id,
            top_k=resolved_top_k,
            meeting_id=meeting_id,
        )
    except VectorStoreError as exc:
        logger.error("Vector search failed for user %d: %s", user_id, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to search meeting embeddings: {exc}",
        )

    filtered_results = [
        item for item in raw_results if item["similarity_score"] >= resolved_min_sim
    ]

    if not filtered_results and meeting_id is not None and raw_results:
        logger.debug(
            "No chunks met similarity threshold %.3f for meeting %d; falling back to top-%d retrieved chunks.",
            resolved_min_sim,
            meeting_id,
            len(raw_results),
        )
        filtered_results = raw_results

    visual_items = _retrieve_visual_evidence(
        db=db,
        user_id=user_id,
        question=question,
        meeting_id=meeting_id,
        limit=int(settings.RAG_VISUAL_TOP_K),
    )
    fusion_items = _retrieve_multimodal_evidence(
        db=db,
        user_id=user_id,
        question=question,
        meeting_id=meeting_id,
        limit=int(settings.RAG_FUSION_TOP_K),
    )

    if not filtered_results and not visual_items and not fusion_items:
        scope_desc = (
            "the selected meeting"
            if meeting_id is not None
            else "your indexed meetings"
        )
        return {
            "answer": (
                f"I could not find relevant information in {scope_desc} to answer your question. "
                "Please make sure the meeting has been transcribed/indexed or has visual analysis completed."
            ),
            "citations": [],
        }

    # Fetch meeting titles for all retrieved evidence (enforcing user_id ownership)
    retrieved_meeting_ids = list(
        {item["meeting_id"] for item in filtered_results}
        | {item["meeting_id"] for item in visual_items}
        | {item["meeting_id"] for item in fusion_items}
    )
    meetings = (
        db.query(Meeting.id, Meeting.title)
        .filter(Meeting.id.in_(retrieved_meeting_ids), Meeting.user_id == user_id)
        .all()
    )
    title_map = {m.id: m.title for m in meetings}

    combined_candidates: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, int, int]] = set()

    for item in filtered_results:
        meta = item.get("metadata") or {}
        m_id = item["meeting_id"]
        if m_id not in title_map:
            continue
        key = ("transcript", m_id, int(item["chunk_index"]))
        if key in seen_keys:
            continue
        seen_keys.add(key)

        combined_candidates.append(
            {
                "evidence_type": "transcript",
                "meeting_id": m_id,
                "meeting_title": title_map[m_id],
                "chunk_index": item["chunk_index"],
                "start_time": meta.get("start_time"),
                "end_time": meta.get("end_time"),
                "segment_ids": meta.get("segment_ids") or [],
                "content": item["content"],
                "similarity_score": round(float(item["similarity_score"]), 4),
            }
        )

    for item in visual_items:
        m_id = item["meeting_id"]
        if m_id not in title_map:
            continue
        key = ("visual", m_id, int(item["visual_observation_id"]))
        if key in seen_keys:
            continue
        seen_keys.add(key)
        item["meeting_title"] = title_map[m_id]
        combined_candidates.append(item)

    for item in fusion_items:
        m_id = item["meeting_id"]
        if m_id not in title_map:
            continue
        key = ("multimodal", m_id, int(item["insight_id"]))
        if key in seen_keys:
            continue
        seen_keys.add(key)
        item["meeting_title"] = title_map[m_id]
        combined_candidates.append(item)

    # Prioritize by relevance within each modality and interleave across modalities
    # so every modality has a fair opportunity under RAG_MAX_CONTEXT_CHARS.
    buckets: dict[str, list[dict[str, Any]]] = {
        "transcript": [],
        "visual": [],
        "multimodal": [],
    }
    for item in combined_candidates:
        ev_type = item.get("evidence_type", "transcript")
        buckets.setdefault(ev_type, []).append(item)

    for bucket in buckets.values():
        bucket.sort(
            key=lambda c: (
                -float(c.get("similarity_score") or 0.0),
                c.get("meeting_id") or 0,
                float(c["start_time"]) if c.get("start_time") is not None else 0.0,
            )
        )

    prioritized_candidates: list[dict[str, Any]] = []
    modality_order = ("transcript", "multimodal", "visual")
    max_bucket_len = max((len(buckets[m]) for m in modality_order), default=0)
    for idx in range(max_bucket_len):
        for m_type in modality_order:
            if idx < len(buckets[m_type]):
                prioritized_candidates.append(buckets[m_type][idx])

    max_chars = max(1000, int(settings.RAG_MAX_CONTEXT_CHARS))
    total_chars = 0
    selected_items: list[dict[str, Any]] = []

    for item in prioritized_candidates:
        content = str(item.get("content") or "").strip()
        if not content:
            continue
        if selected_items and (total_chars + len(content) > max_chars):
            # Skip oversized item and continue checking smaller eligible items
            continue
        if not selected_items and len(content) > max_chars:
            item = {**item, "content": content[:max_chars]}
            total_chars += max_chars
        else:
            total_chars += len(content)
        selected_items.append(item)

    # Sort retained evidence chronologically before building the prompt and citations
    selected_items.sort(
        key=lambda c: (
            c.get("meeting_id") or 0,
            float(c["start_time"]) if c.get("start_time") is not None else 0.0,
            c.get("evidence_type") or "",
        )
    )

    enriched_chunks: list[dict[str, Any]] = []
    citations: list[dict[str, Any]] = []

    for item in selected_items:
        content = str(item.get("content") or "").strip()
        enriched_chunks.append(item)

        excerpt = content[:260].strip()
        if len(content) > 260:
            excerpt += "..."

        ev_type = item["evidence_type"]
        if ev_type == "visual":
            citations.append(
                {
                    "citation_type": "visual",
                    "meeting_id": item["meeting_id"],
                    "meeting_title": item["meeting_title"],
                    "start_time": item.get("start_time"),
                    "end_time": item.get("end_time"),
                    "visual_observation_id": item.get("visual_observation_id"),
                    "source_frame_id": item.get("source_frame_id"),
                    "category": item.get("category"),
                    "excerpt": excerpt,
                    "similarity_score": item.get("similarity_score", 0.0),
                }
            )
        elif ev_type == "multimodal":
            citations.append(
                {
                    "citation_type": "multimodal",
                    "meeting_id": item["meeting_id"],
                    "meeting_title": item["meeting_title"],
                    "start_time": item.get("start_time"),
                    "end_time": item.get("end_time"),
                    "insight_id": item.get("insight_id"),
                    "category": item.get("category"),
                    "audio_segment_ids": item.get("audio_segment_ids") or [],
                    "visual_observation_ids": item.get("visual_observation_ids") or [],
                    "source_frame_ids": item.get("source_frame_ids") or [],
                    "excerpt": excerpt,
                    "similarity_score": item.get("similarity_score", 0.0),
                }
            )
        else:
            citations.append(
                {
                    "citation_type": "transcript",
                    "meeting_id": item["meeting_id"],
                    "meeting_title": item["meeting_title"],
                    "chunk_index": item.get("chunk_index"),
                    "start_time": item.get("start_time"),
                    "end_time": item.get("end_time"),
                    "segment_ids": item.get("segment_ids") or [],
                    "excerpt": excerpt,
                    "similarity_score": item.get("similarity_score", 0.0),
                }
            )

    rag_user_prompt = build_rag_context_prompt(
        question=question,
        retrieved_chunks=enriched_chunks,
    )

    # Include recent prior conversation turns (excluding the current question which is in rag_user_prompt)
    llm_messages: list[dict[str, str]] = []
    if conversation_history:
        prior = conversation_history[:-1] if len(conversation_history) > 1 else []
        llm_messages.extend(prior[-6:])
    llm_messages.append({"role": "user", "content": rag_user_prompt})

    try:
        answer_text = await generate_chat_response(
            messages=llm_messages,
            system_prompt=RAG_CHAT_SYSTEM_PROMPT,
        )
    except (OllamaConnectionError, OllamaModelNotFoundError, LLMServiceError, Exception) as exc:
        logger.error("RAG LLM generation failed for user %d: %s", user_id, exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Local AI model generation failed: {exc}. Your message was saved.",
        )

    return {
        "answer": answer_text,
        "citations": citations,
    }
