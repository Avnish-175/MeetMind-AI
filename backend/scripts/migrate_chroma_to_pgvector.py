"""Idempotent batch migration utility: ChromaDB -> PostgreSQL + pgvector (meeting_chunks).

Usage:
    python backend/scripts/migrate_chroma_to_pgvector.py               # Dry-run (default)
    python backend/scripts/migrate_chroma_to_pgvector.py --execute     # Execute writes
    python backend/scripts/migrate_chroma_to_pgvector.py --execute --batch-size 100
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from sqlalchemy import func, select, tuple_
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

# Ensure backend/ is on sys.path so `app.*` imports resolve regardless of CWD
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings
from app.database.session import SessionLocal
from app.models.meeting import Meeting
from app.models.meeting_chunk import MeetingChunk
from app.services.vector_store_chroma_legacy import get_chroma_client

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("migrate_chroma_to_pgvector")


@dataclass
class RecordIssue:
    """Details of an invalid, conflicting, or failed migration record."""

    record_id: str
    category: str  # "invalid" | "conflict" | "failed"
    reason: str


@dataclass
class MigrationReport:
    """Tracks all counters and issues for the ChromaDB -> pgvector migration."""

    dry_run: bool
    total_source_records: int = 0
    initial_pg_count: int = 0
    final_pg_count: int = 0
    already_present_identical: int = 0
    newly_inserted: int = 0
    would_insert: int = 0
    skipped_already_migrated: int = 0
    invalid_records: list[RecordIssue] = field(default_factory=list)
    conflicting_records: list[RecordIssue] = field(default_factory=list)
    failed_records: list[RecordIssue] = field(default_factory=list)
    seen_source_ids: set[str] = field(default_factory=set, repr=False)
    seen_source_triplets: set[tuple[int, int, int]] = field(default_factory=set, repr=False)

    @property
    def invalid_count(self) -> int:
        return len(self.invalid_records)

    @property
    def conflict_count(self) -> int:
        return len(self.conflicting_records)

    @property
    def failed_count(self) -> int:
        return len(self.failed_records)

    @property
    def accounted_count(self) -> int:
        return (
            self.skipped_already_migrated
            + self.newly_inserted
            + (self.would_insert if self.dry_run else 0)
            + self.invalid_count
            + self.conflict_count
            + self.failed_count
        )

    @property
    def all_accounted_for(self) -> bool:
        return self.accounted_count == self.total_source_records

    @property
    def is_clean(self) -> bool:
        return (
            self.all_accounted_for
            and self.invalid_count == 0
            and self.conflict_count == 0
            and self.failed_count == 0
        )


def _to_float_list(raw_embedding: Any) -> list[float]:
    """Convert a ChromaDB embedding (list or ndarray) to a validated list of finite floats."""
    if raw_embedding is None:
        raise ValueError("Missing embedding.")

    if hasattr(raw_embedding, "tolist"):
        seq = raw_embedding.tolist()
    elif isinstance(raw_embedding, (list, tuple)):
        seq = list(raw_embedding)
    else:
        raise ValueError(f"Unsupported embedding type: {type(raw_embedding).__name__}.")

    expected_dim = int(settings.EMBEDDING_DIMENSION)
    if len(seq) != expected_dim:
        raise ValueError(
            f"Embedding dimension mismatch: expected {expected_dim}, got {len(seq)}."
        )

    result: list[float] = []
    for idx, val in enumerate(seq):
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            raise ValueError(
                f"Non-numeric embedding value at index {idx}: {type(val).__name__}."
            )
        fval = float(val)
        if not math.isfinite(fval):
            raise ValueError(f"Non-finite embedding value at index {idx}: {val}.")
        result.append(fval)

    return result


def _parse_int(value: Any, field_name: str, *, allow_zero: bool = False) -> int:
    """Validate and parse an integer metadata field (rejecting booleans)."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"Metadata '{field_name}' must be an integer, got {value!r}.")
    if allow_zero:
        if value < 0:
            raise ValueError(f"Metadata '{field_name}' must be >= 0, got {value}.")
    else:
        if value <= 0:
            raise ValueError(f"Metadata '{field_name}' must be > 0, got {value}.")
    return int(value)


def _normalize_metadata(
    raw_meta: Any,
    meeting_id: int,
    user_id: int,
    chunk_index: int,
) -> dict[str, Any]:
    """Convert ChromaDB scalar metadata into MeetingChunk JSONB representation."""
    normalized: dict[str, Any] = dict(raw_meta)
    normalized["meeting_id"] = meeting_id
    normalized["user_id"] = user_id
    normalized["chunk_index"] = chunk_index

    if "segment_ids" in normalized and isinstance(normalized["segment_ids"], str):
        try:
            parsed = json.loads(normalized["segment_ids"])
            if isinstance(parsed, list):
                normalized["segment_ids"] = parsed
        except Exception:
            # Preserve original string if it cannot be parsed as JSON
            pass

    return normalized


def _validate_source_record(
    raw_id: Any,
    raw_doc: Any,
    raw_meta: Any,
    raw_emb: Any,
) -> dict[str, Any]:
    """Validate a single ChromaDB record and return normalized MeetingChunk fields."""
    if not isinstance(raw_id, str) or not raw_id.strip():
        raise ValueError(f"Invalid record ID: {raw_id!r}.")
    if len(raw_id) > 128:
        raise ValueError(f"Record ID exceeds 128 characters ({len(raw_id)}).")

    if not isinstance(raw_doc, str) or not raw_doc.strip():
        raise ValueError("Document content must be a non-empty string.")

    if not isinstance(raw_meta, dict):
        raise ValueError(f"Metadata must be a dict, got {type(raw_meta).__name__}.")

    for req_key in ("meeting_id", "user_id", "chunk_index"):
        if req_key not in raw_meta:
            raise ValueError(f"Missing required metadata key '{req_key}'.")

    meeting_id = _parse_int(raw_meta["meeting_id"], "meeting_id", allow_zero=False)
    user_id = _parse_int(raw_meta["user_id"], "user_id", allow_zero=False)
    chunk_index = _parse_int(raw_meta["chunk_index"], "chunk_index", allow_zero=True)
    embedding = _to_float_list(raw_emb)
    chunk_metadata = _normalize_metadata(raw_meta, meeting_id, user_id, chunk_index)

    return {
        "id": raw_id,
        "meeting_id": meeting_id,
        "user_id": user_id,
        "chunk_index": chunk_index,
        "content": raw_doc,
        "embedding": embedding,
        "chunk_metadata": chunk_metadata,
    }


def _embeddings_equal(pg_emb: Any, src_emb: list[float]) -> bool:
    """Compare PostgreSQL float32 vector with source float list within float32 precision."""
    if pg_emb is None:
        return False
    pg_list = pg_emb.tolist() if hasattr(pg_emb, "tolist") else list(pg_emb)
    if len(pg_list) != len(src_emb):
        return False
    return all(
        math.isclose(float(a), float(b), rel_tol=1e-5, abs_tol=1e-6)
        for a, b in zip(pg_list, src_emb)
    )


def _records_identical(existing: MeetingChunk, candidate: dict[str, Any]) -> bool:
    """Return True if an existing PostgreSQL MeetingChunk matches the candidate record."""
    if existing.meeting_id != candidate["meeting_id"]:
        return False
    if existing.user_id != candidate["user_id"]:
        return False
    if existing.chunk_index != candidate["chunk_index"]:
        return False
    if existing.content != candidate["content"]:
        return False
    if (existing.chunk_metadata or {}) != candidate["chunk_metadata"]:
        return False
    if not _embeddings_equal(existing.embedding, candidate["embedding"]):
        return False
    return True


def _get_pg_count(session: Session) -> int:
    """Return total row count in meeting_chunks."""
    return int(session.scalar(select(func.count()).select_from(MeetingChunk)) or 0)


def _process_batch(
    session: Session,
    batch_ids: list[Any],
    batch_docs: list[Any],
    batch_metas: list[Any],
    batch_embs: list[Any],
    report: MigrationReport,
) -> None:
    """Validate, verify ownership, detect conflicts, and insert a single batch."""
    validated: list[dict[str, Any]] = []

    for idx, (raw_id, raw_doc, raw_meta, raw_emb) in enumerate(
        zip(batch_ids, batch_docs, batch_metas, batch_embs)
    ):
        rec_label = str(raw_id) if raw_id is not None else f"<unknown@{idx}>"
        try:
            record = _validate_source_record(raw_id, raw_doc, raw_meta, raw_emb)
        except ValueError as exc:
            report.invalid_records.append(
                RecordIssue(record_id=rec_label, category="invalid", reason=str(exc))
            )
            continue

        triplet = (record["meeting_id"], record["user_id"], record["chunk_index"])
        if record["id"] in report.seen_source_ids or triplet in report.seen_source_triplets:
            report.conflicting_records.append(
                RecordIssue(
                    record_id=record["id"],
                    category="conflict",
                    reason=f"Duplicate ID or (meeting_id, user_id, chunk_index) {triplet} in source collection.",
                )
            )
            continue
        report.seen_source_ids.add(record["id"])
        report.seen_source_triplets.add(triplet)
        validated.append(record)

    if not validated:
        return

    # Phase 4.5: Verify meeting existence and user ownership in PostgreSQL
    meeting_ids = {r["meeting_id"] for r in validated}
    meeting_rows = session.execute(
        select(Meeting.id, Meeting.user_id).where(Meeting.id.in_(meeting_ids))
    ).all()
    meeting_owner_map = {int(m_id): int(u_id) for m_id, u_id in meeting_rows}

    ownership_verified: list[dict[str, Any]] = []
    for record in validated:
        m_id = record["meeting_id"]
        u_id = record["user_id"]
        if m_id not in meeting_owner_map:
            report.invalid_records.append(
                RecordIssue(
                    record_id=record["id"],
                    category="invalid",
                    reason=f"Referenced meeting_id={m_id} does not exist in PostgreSQL.",
                )
            )
            continue
        if meeting_owner_map[m_id] != u_id:
            report.invalid_records.append(
                RecordIssue(
                    record_id=record["id"],
                    category="invalid",
                    reason=(
                        f"Ownership mismatch: meeting_id={m_id} is owned by "
                        f"user_id={meeting_owner_map[m_id]}, source record has user_id={u_id}."
                    ),
                )
            )
            continue
        ownership_verified.append(record)

    if not ownership_verified:
        return

    # Phase 4.4: Check existing PostgreSQL rows for PK and unique-constraint conflicts
    candidate_ids = [r["id"] for r in ownership_verified]
    candidate_triplets = [
        (r["meeting_id"], r["user_id"], r["chunk_index"]) for r in ownership_verified
    ]

    existing_by_id: dict[str, MeetingChunk] = {
        row.id: row
        for row in session.scalars(
            select(MeetingChunk).where(MeetingChunk.id.in_(candidate_ids))
        ).all()
    }
    existing_by_triplet: dict[tuple[int, int, int], MeetingChunk] = {
        (row.meeting_id, row.user_id, row.chunk_index): row
        for row in session.scalars(
            select(MeetingChunk).where(
                tuple_(
                    MeetingChunk.meeting_id,
                    MeetingChunk.user_id,
                    MeetingChunk.chunk_index,
                ).in_(candidate_triplets)
            )
        ).all()
    }

    to_insert: list[dict[str, Any]] = []
    for record in ownership_verified:
        rec_id = record["id"]
        triplet = (record["meeting_id"], record["user_id"], record["chunk_index"])

        if rec_id in existing_by_id:
            existing = existing_by_id[rec_id]
            if _records_identical(existing, record):
                report.already_present_identical += 1
                report.skipped_already_migrated += 1
            else:
                report.conflicting_records.append(
                    RecordIssue(
                        record_id=rec_id,
                        category="conflict",
                        reason=(
                            f"Primary key '{rec_id}' already exists in PostgreSQL with "
                            "different content, metadata, ownership, or embedding."
                        ),
                    )
                )
            continue

        if triplet in existing_by_triplet:
            existing = existing_by_triplet[triplet]
            report.conflicting_records.append(
                RecordIssue(
                    record_id=rec_id,
                    category="conflict",
                    reason=(
                        f"Unique constraint conflict on (meeting_id={triplet[0]}, "
                        f"user_id={triplet[1]}, chunk_index={triplet[2]}): "
                        f"existing row has id='{existing.id}'."
                    ),
                )
            )
            continue

        to_insert.append(record)

    if not to_insert:
        return

    if report.dry_run:
        report.would_insert += len(to_insert)
        return

    try:
        session.add_all([MeetingChunk(**rec) for rec in to_insert])
        session.commit()
        report.newly_inserted += len(to_insert)
    except SQLAlchemyError as exc:
        session.rollback()
        logger.error("Batch insert failed and rolled back: %s", exc)
        for rec in to_insert:
            report.failed_records.append(
                RecordIssue(
                    record_id=rec["id"],
                    category="failed",
                    reason=f"PostgreSQL batch insert error: {exc}",
                )
            )


def run_migration(*, execute: bool, batch_size: int, fail_fast: bool = False) -> MigrationReport:
    """Inspect ChromaDB collection in batches and migrate records to PostgreSQL."""
    if batch_size <= 0:
        raise ValueError("batch_size must be a positive integer.")

    report = MigrationReport(dry_run=not execute)

    if not os.path.exists(settings.CHROMA_PERSIST_DIRECTORY):
        raise FileNotFoundError(
            f"ChromaDB persistence directory '{settings.CHROMA_PERSIST_DIRECTORY}' does not exist."
        )

    client = get_chroma_client()
    try:
        collection = client.get_collection(name=settings.CHROMA_COLLECTION_NAME)
    except Exception as exc:
        raise RuntimeError(
            f"ChromaDB collection '{settings.CHROMA_COLLECTION_NAME}' does not exist or could not be accessed: {exc}"
        ) from exc

    report.total_source_records = int(collection.count())

    with SessionLocal() as session:
        report.initial_pg_count = _get_pg_count(session)
        logger.info(
            "Starting migration (%s): source ChromaDB '%s' has %d records; "
            "destination PostgreSQL meeting_chunks has %d records.",
            "EXECUTE" if execute else "DRY-RUN",
            settings.CHROMA_COLLECTION_NAME,
            report.total_source_records,
            report.initial_pg_count,
        )

        offset = 0
        batch_num = 0
        while offset < report.total_source_records:
            batch_num += 1
            page = collection.get(
                limit=batch_size,
                offset=offset,
                include=["documents", "metadatas", "embeddings"],
            )
            batch_ids = page.get("ids") or []
            if not batch_ids:
                break

            batch_docs = page.get("documents")
            batch_metas = page.get("metadatas")
            batch_embs = page.get("embeddings")
            if (
                batch_docs is None
                or batch_metas is None
                or batch_embs is None
                or len(batch_docs) != len(batch_ids)
                or len(batch_metas) != len(batch_ids)
                or len(batch_embs) != len(batch_ids)
            ):
                msg = (
                    f"Inconsistent ChromaDB page at offset={offset}: "
                    f"ids={len(batch_ids)}, "
                    f"documents={len(batch_docs) if batch_docs is not None else 'None'}, "
                    f"metadatas={len(batch_metas) if batch_metas is not None else 'None'}, "
                    f"embeddings={len(batch_embs) if batch_embs is not None else 'None'}."
                )
                logger.error(msg)
                report.failed_records.append(
                    RecordIssue(record_id=f"<page@{offset}>", category="failed", reason=msg)
                )
                break

            _process_batch(
                session=session,
                batch_ids=batch_ids,
                batch_docs=batch_docs,
                batch_metas=batch_metas,
                batch_embs=batch_embs,
                report=report,
            )

            offset += len(batch_ids)
            logger.info(
                "Batch %d processed (%d/%d): inserted=%d would_insert=%d skipped=%d invalid=%d conflicts=%d failed=%d",
                batch_num,
                min(offset, report.total_source_records),
                report.total_source_records,
                report.newly_inserted,
                report.would_insert,
                report.skipped_already_migrated,
                report.invalid_count,
                report.conflict_count,
                report.failed_count,
            )

            if fail_fast and (
                report.invalid_count > 0
                or report.conflict_count > 0
                or report.failed_count > 0
            ):
                logger.error("Stopping early due to --fail-fast after encountering issues.")
                break

        report.final_pg_count = _get_pg_count(session)

    return report


def _print_report(report: MigrationReport) -> None:
    """Print the final human-readable migration summary and verification status."""
    mode_label = "DRY-RUN (no PostgreSQL writes performed)" if report.dry_run else "EXECUTE"
    print("\n" + "=" * 72)
    print(f"ChromaDB -> PostgreSQL (pgvector) Migration Report [{mode_label}]")
    print("=" * 72)
    print(f"Total records found in ChromaDB:               {report.total_source_records}")
    print(f"Initial PostgreSQL meeting_chunks count:       {report.initial_pg_count}")
    print(f"Already present identically in PostgreSQL:     {report.already_present_identical}")
    if report.dry_run:
        print(f"Records eligible to insert (dry-run):          {report.would_insert}")
    print(f"Newly inserted into PostgreSQL:                {report.newly_inserted}")
    print(f"Skipped (already migrated identically):        {report.skipped_already_migrated}")
    print(f"Invalid records:                               {report.invalid_count}")
    print(f"Conflicting records:                           {report.conflict_count}")
    print(f"Failed records:                                {report.failed_count}")
    print(f"Final PostgreSQL meeting_chunks count:         {report.final_pg_count}")
    print(f"All source records accounted for:              {report.all_accounted_for}")
    if report.dry_run:
        status_label = "DRY-RUN CLEAN / READY" if report.is_clean else "DRY-RUN INCOMPLETE / HAS ISSUES"
    else:
        status_label = "COMPLETE / CLEAN" if report.is_clean else "INCOMPLETE / HAS ISSUES"
    print(f"Migration status:                              {status_label}")
    print("=" * 72)

    all_issues = (
        report.invalid_records + report.conflicting_records + report.failed_records
    )
    if all_issues:
        print("\nRecorded Issues (up to first 50):")
        for issue in all_issues[:50]:
            print(f"  - [{issue.category.upper()}] id={issue.record_id}: {issue.reason}")
        if len(all_issues) > 50:
            print(f"  ... and {len(all_issues) - 50} more issues.")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Migrate existing ChromaDB meeting chunks into PostgreSQL + pgvector."
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Execute PostgreSQL writes. Without this flag, runs in dry-run mode.",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=100,
        help="Number of ChromaDB records to read and process per batch (default: 100).",
    )
    parser.add_argument(
        "--fail-fast",
        action="store_true",
        help="Stop immediately after the first batch containing invalid, conflicting, or failed records.",
    )
    return parser.parse_args(argv)


def main() -> int:
    args = parse_args()
    try:
        report = run_migration(
            execute=args.execute,
            batch_size=args.batch_size,
            fail_fast=args.fail_fast,
        )
    except Exception as exc:
        logger.exception("Migration aborted with unexpected error: %s", exc)
        return 1

    _print_report(report)
    return 0 if report.is_clean else 1


if __name__ == "__main__":
    raise SystemExit(main())
