import json
import logging
import math
from contextlib import contextmanager
from typing import Any, Iterator

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.session import SessionLocal
from app.models.meeting_chunk import MeetingChunk

logger = logging.getLogger(__name__)


class VectorStoreError(Exception):
    """Base exception for vector storage and retrieval errors."""


class VectorValidationError(VectorStoreError, ValueError):
    """Raised when vector dimensions, content, or parameters are invalid."""


@contextmanager
def _session_scope(db: Session | None, *, write: bool) -> Iterator[Session]:
    """Yield a caller-provided Session (with a savepoint for writes) or manage a local SessionLocal."""
    if db is not None:
        if write:
            with db.begin_nested():
                yield db
        else:
            yield db
        return

    session = SessionLocal()
    try:
        yield session
        if write:
            session.commit()
    except Exception:
        if write:
            session.rollback()
        raise
    finally:
        session.close()


def _validate_vector(embedding: list[float]) -> list[float]:
    """Validate that an embedding is a finite numeric list matching the configured dimension."""
    if not isinstance(embedding, list):
        raise VectorValidationError(
            f"Embedding must be a list of floats, got {type(embedding).__name__}."
        )

    expected_dim = int(settings.EMBEDDING_DIMENSION)
    if len(embedding) != expected_dim:
        raise VectorValidationError(
            f"Embedding dimension mismatch: expected {expected_dim}, got {len(embedding)}."
        )

    validated: list[float] = []
    for idx, val in enumerate(embedding):
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            raise VectorValidationError(
                f"Embedding element at index {idx} must be numeric, got {type(val).__name__}."
            )
        fval = float(val)
        if not math.isfinite(fval):
            raise VectorValidationError(
                f"Embedding element at index {idx} is not finite ({val})."
            )
        validated.append(fval)

    return validated


def _validate_content(content: str) -> str:
    """Validate that chunk content is a non-empty string."""
    if not isinstance(content, str) or not content.strip():
        raise VectorValidationError("Chunk content must be a non-empty string.")
    return content.strip()


def _serialize_metadata(
    meeting_id: int,
    user_id: int,
    chunk_index: int,
    raw_metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Normalize chunk metadata for PostgreSQL JSONB storage."""
    meta: dict[str, Any] = {
        "meeting_id": int(meeting_id),
        "user_id": int(user_id),
        "chunk_index": int(chunk_index),
    }
    if raw_metadata:
        for k, v in raw_metadata.items():
            if v is not None:
                meta[k] = v
    return meta


def _deserialize_metadata(meta: dict[str, Any] | None) -> dict[str, Any]:
    """Deserialize metadata retrieved from PostgreSQL JSONB, restoring complex types if stringified."""
    if not meta:
        return {}
    deserialized: dict[str, Any] = dict(meta)
    if "segment_ids" in deserialized and isinstance(deserialized["segment_ids"], str):
        try:
            deserialized["segment_ids"] = json.loads(deserialized["segment_ids"])
        except Exception:
            deserialized["segment_ids"] = []
    return deserialized


def _build_chunk_rows(
    meeting_id: int,
    user_id: int,
    items: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Validate a batch of chunk items and build MeetingChunk row payloads."""
    if not isinstance(items, list) or len(items) == 0:
        raise VectorValidationError("Batch items must be a non-empty list.")

    rows: list[dict[str, Any]] = []
    seen_chunk_indices: set[int] = set()

    for idx, item in enumerate(items):
        if not isinstance(item, dict):
            raise VectorValidationError(f"Batch item at index {idx} must be a dict.")
        clean_content = _validate_content(item.get("content", ""))
        clean_vector = _validate_vector(item.get("embedding", []))
        chunk_index = item.get("chunk_index", idx)
        if isinstance(chunk_index, bool) or not isinstance(chunk_index, int) or chunk_index < 0:
            raise VectorValidationError(
                f"Invalid chunk_index at batch index {idx}: {chunk_index}"
            )
        if chunk_index in seen_chunk_indices:
            raise VectorValidationError(
                f"Duplicate chunk_index {chunk_index} in batch for meeting {meeting_id}."
            )
        seen_chunk_indices.add(chunk_index)

        metadata = item.get("metadata")
        if metadata is not None and not isinstance(metadata, dict):
            raise VectorValidationError(
                f"metadata at batch index {idx} must be a dict or None."
            )

        doc_id = f"m_{int(meeting_id)}_u_{int(user_id)}_c_{chunk_index}"
        chunk_meta = _serialize_metadata(meeting_id, user_id, chunk_index, metadata)

        rows.append(
            {
                "id": doc_id,
                "meeting_id": int(meeting_id),
                "user_id": int(user_id),
                "chunk_index": int(chunk_index),
                "content": clean_content,
                "embedding": clean_vector,
                "chunk_metadata": chunk_meta,
            }
        )

    return rows


def _upsert_chunk_rows(session: Session, rows: list[dict[str, Any]]) -> None:
    """Execute a single PostgreSQL ON CONFLICT DO UPDATE upsert for all chunk rows."""
    stmt = pg_insert(MeetingChunk).values(rows)
    stmt = stmt.on_conflict_do_update(
        index_elements=[MeetingChunk.id],
        set_={
            "meeting_id": stmt.excluded.meeting_id,
            "user_id": stmt.excluded.user_id,
            "chunk_index": stmt.excluded.chunk_index,
            "content": stmt.excluded.content,
            "embedding": stmt.excluded.embedding,
            "chunk_metadata": stmt.excluded.chunk_metadata,
        },
    )
    session.execute(stmt)


def store_embedding(
    meeting_id: int,
    user_id: int,
    content: str,
    embedding: list[float],
    chunk_index: int = 0,
    metadata: dict[str, Any] | None = None,
    db: Session | None = None,
) -> dict[str, Any]:
    """Persist a single meeting chunk embedding in PostgreSQL via pgvector."""
    clean_content = _validate_content(content)
    clean_vector = _validate_vector(embedding)
    if isinstance(chunk_index, bool) or not isinstance(chunk_index, int) or chunk_index < 0:
        raise VectorValidationError("chunk_index must be a non-negative integer.")
    if metadata is not None and not isinstance(metadata, dict):
        raise VectorValidationError("metadata must be a dict or None.")

    doc_id = f"m_{int(meeting_id)}_u_{int(user_id)}_c_{chunk_index}"
    chunk_meta = _serialize_metadata(meeting_id, user_id, chunk_index, metadata)
    row = {
        "id": doc_id,
        "meeting_id": int(meeting_id),
        "user_id": int(user_id),
        "chunk_index": int(chunk_index),
        "content": clean_content,
        "embedding": clean_vector,
        "chunk_metadata": chunk_meta,
    }

    try:
        with _session_scope(db, write=True) as session:
            _upsert_chunk_rows(session, [row])
        logger.info(
            "Stored embedding %s in PostgreSQL for meeting %d (user %d, chunk %d)",
            doc_id,
            meeting_id,
            user_id,
            chunk_index,
        )
        return {
            "id": doc_id,
            "meeting_id": int(meeting_id),
            "user_id": int(user_id),
            "chunk_index": int(chunk_index),
            "content": clean_content,
        }
    except VectorValidationError:
        raise
    except Exception as exc:
        logger.error("Failed to store embedding in PostgreSQL: %s", exc)
        raise VectorStoreError(f"Failed to store embedding in PostgreSQL: {exc}") from exc


def store_embeddings_batch(
    meeting_id: int,
    user_id: int,
    items: list[dict[str, Any]],
    db: Session | None = None,
) -> list[str]:
    """Persist multiple chunk embeddings for a meeting in PostgreSQL in a single transaction."""
    rows = _build_chunk_rows(meeting_id=meeting_id, user_id=user_id, items=items)
    ids = [row["id"] for row in rows]

    try:
        with _session_scope(db, write=True) as session:
            _upsert_chunk_rows(session, rows)
        logger.info(
            "Stored %d embeddings in batch in PostgreSQL for meeting %d (user %d)",
            len(ids),
            meeting_id,
            user_id,
        )
        return ids
    except VectorValidationError:
        raise
    except Exception as exc:
        logger.error("Failed to store batch embeddings in PostgreSQL: %s", exc)
        raise VectorStoreError(f"Failed to store batch embeddings in PostgreSQL: {exc}") from exc


def delete_meeting_embeddings(
    meeting_id: int,
    user_id: int,
    db: Session | None = None,
) -> int:
    """Delete all embeddings for a meeting owned by `user_id` from PostgreSQL. Returns count."""
    stmt = delete(MeetingChunk).where(
        MeetingChunk.meeting_id == int(meeting_id),
        MeetingChunk.user_id == int(user_id),
    )
    try:
        with _session_scope(db, write=True) as session:
            result = session.execute(stmt)
            deleted_count = int(result.rowcount or 0)
        if deleted_count > 0:
            logger.info(
                "Deleted %d embeddings from PostgreSQL for meeting %d (user %d)",
                deleted_count,
                meeting_id,
                user_id,
            )
        return deleted_count
    except Exception as exc:
        logger.error("Failed to delete embeddings from PostgreSQL: %s", exc)
        raise VectorStoreError(f"Failed to delete embeddings from PostgreSQL: {exc}") from exc


def atomic_replace_meeting_embeddings(
    meeting_id: int,
    user_id: int,
    items: list[dict[str, Any]],
    db: Session | None = None,
) -> list[str]:
    """Transactionally replace all chunk embeddings for a meeting in PostgreSQL.

    Validates all replacement chunks first, then upserts the new chunks and deletes
    any stale chunk IDs for the same `(meeting_id, user_id)` inside a single
    transaction (or savepoint when a caller-owned `db` session is provided).
    Any failure rolls back the replacement and preserves existing vectors.
    """
    rows = _build_chunk_rows(meeting_id=meeting_id, user_id=user_id, items=items)
    new_ids = [row["id"] for row in rows]

    try:
        with _session_scope(db, write=True) as session:
            _upsert_chunk_rows(session, rows)
            stale_delete_stmt = delete(MeetingChunk).where(
                MeetingChunk.meeting_id == int(meeting_id),
                MeetingChunk.user_id == int(user_id),
                MeetingChunk.id.notin_(new_ids),
            )
            stale_result = session.execute(stale_delete_stmt)
            pruned_count = int(stale_result.rowcount or 0)

        if pruned_count > 0:
            logger.info(
                "Pruned %d stale embedding vectors for meeting %d in PostgreSQL",
                pruned_count,
                meeting_id,
            )
        return new_ids
    except VectorValidationError:
        raise
    except Exception as exc:
        logger.error(
            "Failed atomic replacement of embeddings in PostgreSQL for meeting %d: %s",
            meeting_id,
            exc,
        )
        raise VectorStoreError(
            f"Failed atomic replacement of embeddings in PostgreSQL: {exc}"
        ) from exc


def get_meeting_chunk_count(
    meeting_id: int,
    user_id: int,
    db: Session | None = None,
) -> int:
    """Return the total number of indexed chunks stored in PostgreSQL for a meeting."""
    stmt = (
        select(func.count())
        .select_from(MeetingChunk)
        .where(
            MeetingChunk.meeting_id == int(meeting_id),
            MeetingChunk.user_id == int(user_id),
        )
    )
    try:
        with _session_scope(db, write=False) as session:
            count = session.scalar(stmt)
        return int(count or 0)
    except Exception as exc:
        logger.error("Failed to get chunk count from PostgreSQL: %s", exc)
        return 0


def search_similar_embeddings(
    query_embedding: list[float],
    user_id: int,
    top_k: int = 5,
    meeting_id: int | None = None,
    db: Session | None = None,
) -> list[dict[str, Any]]:
    """Search for semantically similar meeting chunks using pgvector cosine distance.

    Always enforces `user_id` ownership filtering. If `meeting_id` is provided,
    results are further restricted to that meeting owned by `user_id`.
    """
    clean_query = _validate_vector(query_embedding)
    if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k <= 0:
        raise VectorValidationError("top_k must be a positive integer.")

    distance_col = MeetingChunk.embedding.cosine_distance(clean_query).label("distance")
    stmt = select(MeetingChunk, distance_col).where(
        MeetingChunk.user_id == int(user_id)
    )
    if meeting_id is not None:
        stmt = stmt.where(MeetingChunk.meeting_id == int(meeting_id))

    stmt = stmt.order_by(distance_col.asc()).limit(int(top_k))

    try:
        with _session_scope(db, write=False) as session:
            rows = session.execute(stmt).all()
    except Exception as exc:
        logger.error("PostgreSQL vector search failed: %s", exc)
        raise VectorStoreError(f"PostgreSQL vector search failed: {exc}") from exc

    results: list[dict[str, Any]] = []
    for chunk, raw_distance in rows:
        meta = _deserialize_metadata(chunk.chunk_metadata)
        distance = float(raw_distance) if raw_distance is not None else 1.0
        # pgvector cosine distance is in [0, 2]; similarity = 1.0 - distance
        similarity_score = max(0.0, min(1.0, 1.0 - distance))

        results.append(
            {
                "id": chunk.id,
                "meeting_id": int(chunk.meeting_id),
                "content": str(chunk.content),
                "chunk_index": int(chunk.chunk_index),
                "metadata": meta,
                "similarity_score": similarity_score,
            }
        )

    return results
