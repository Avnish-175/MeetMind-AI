# MeetMind AI — ChromaDB to PostgreSQL (`pgvector`) Migration Guide

## 1. Migration Architecture

MeetMind AI stores meeting transcript chunk embeddings in PostgreSQL using `pgvector` (`meeting_chunks` table, `vector(384)` column, `JSONB` metadata, and an HNSW cosine index).

- **ORM Model:** `backend/app/models/meeting_chunk.py` (`MeetingChunk`)
- **Alembic Schema Migration:** `backend/migrations/versions/k6f7a8b9c0d1_add_pgvector_and_meeting_chunks_table.py`
- **Active Vector Service:** `backend/app/services/vector_store_service.py` (PostgreSQL + `pgvector`)
- **Legacy Rollback Service:** `backend/app/services/vector_store_chroma_legacy.py` (ChromaDB)
- **Data Migration Utility:** `backend/scripts/migrate_chroma_to_pgvector.py`

The migration utility reads existing vectors from the local ChromaDB `PersistentClient` (`settings.CHROMA_PERSIST_DIRECTORY`, collection `settings.CHROMA_COLLECTION_NAME`) in paginated batches and inserts them into PostgreSQL `meeting_chunks` without modifying ChromaDB or regenerating embeddings.

---

## 2. Prerequisites

1. **Python Dependencies:** Install `backend/requirements.txt` for normal runtime (`pgvector>=0.3.0`, `sqlalchemy>=2.0.0`, `psycopg[binary]>=3.2.0`). To run the ChromaDB migration utility or roll back to ChromaDB in a fresh environment, install the migration-only dependencies:
   ```powershell
   pip install -r backend/requirements-migration.txt
   ```
2. **PostgreSQL `pgvector` Extension:** The PostgreSQL server hosting `meetmind_db` (from `DATABASE_URL` in `backend/.env`) must have the `pgvector` extension installed (`>= 0.5.0` for HNSW support).
3. **Database Schema:** Run Alembic migrations (`alembic upgrade head` from `backend/`) so `CREATE EXTENSION IF NOT EXISTS vector`, the `meeting_chunks` table, constraints, and the HNSW index exist in `meetmind_db`.
4. **Source Data:** Existing ChromaDB data remains intact at `storage/vector_db/chroma`.

---

## 3. Dry-Run Behavior (Default)

Running the script without `--execute` performs a **dry-run**:

```bash
python backend/scripts/migrate_chroma_to_pgvector.py
```

In dry-run mode:
- Reads all ChromaDB records in batches (`ids`, `documents`, `metadatas`, `embeddings`).
- Validates every record (ID length, non-empty content, 384-dim finite embedding, required metadata keys).
- Verifies referenced `meeting_id` exists in PostgreSQL `meetings` and belongs to `user_id`.
- Checks PostgreSQL `meeting_chunks` for already-migrated identical records and conflicts.
- Logs batch progress and prints the full verification report, including `would_insert` count.
- **Performs zero writes** to PostgreSQL and zero modifications to ChromaDB.

---

## 4. Execution Options

```bash
# Dry-run with default batch size (100)
python backend/scripts/migrate_chroma_to_pgvector.py

# Execute migration against PostgreSQL
python backend/scripts/migrate_chroma_to_pgvector.py --execute

# Execute with custom batch size
python backend/scripts/migrate_chroma_to_pgvector.py --execute --batch-size 250

# Stop immediately on the first batch with invalid, conflicting, or failed records
python backend/scripts/migrate_chroma_to_pgvector.py --execute --fail-fast
```

---

## 5. Resuming Interrupted Migrations

The migration utility is **idempotent**:
- Each batch is committed in its own PostgreSQL transaction. If a batch fails, it is rolled back without affecting previously committed batches.
- Re-running `python backend/scripts/migrate_chroma_to_pgvector.py --execute` scans ChromaDB again, detects rows already present identically in `meeting_chunks`, skips them (`skipped_already_migrated`), and inserts only the remaining un-migrated records.
- No existing PostgreSQL records are deleted or overwritten.

---

## 6. Conflict Handling

The script never silently overwrites existing PostgreSQL rows:

- **Identical Record (`id` matches and all fields match):** Counted under `already_present_identical` and `skipped_already_migrated`. Embedding comparison uses `float32` tolerance (`rel_tol=1e-5, abs_tol=1e-6`) to account for `pgvector`'s 32-bit float storage.
- **Primary Key Conflict (`id` exists with different `meeting_id`, `user_id`, `chunk_index`, `content`, `metadata`, or `embedding`):** Recorded in `conflicting_records` and skipped.
- **Unique Constraint Conflict (`(meeting_id, user_id, chunk_index)` exists under a different `id`):** Recorded in `conflicting_records` and skipped.
- **Invalid / Ownership Mismatch Records:** Missing/non-finite/wrong-dimension embeddings, missing metadata keys, non-existent `meeting_id`, or `meeting.user_id != record.user_id` are recorded in `invalid_records` and never inserted.

If any invalid, conflicting, or failed records occur, the migration is marked **`INCOMPLETE / HAS ISSUES`** and exits with code `1`.

---

## 7. Verification Criteria

A migration run is considered complete and clean only when:
1. `All source records accounted for: True` (`skipped_already_migrated + newly_inserted + invalid + conflicts + failed == total_source_records`).
2. `Invalid records: 0`
3. `Conflicting records: 0`
4. `Failed records: 0`
5. `Migration status: COMPLETE / CLEAN` (for `--execute`) or `DRY-RUN CLEAN / READY` (for dry-run), and exit code `0`.

---

## 8. Manual Rollback Procedure

ChromaDB data (`storage/vector_db/chroma`) and `chromadb` in `backend/requirements.txt` are preserved untouched. If you need to roll back temporarily to ChromaDB:

1. Ensure `chromadb` is installed (`pip install -r backend/requirements-migration.txt`).
2. Replace `backend/app/services/vector_store_service.py` with the preserved legacy module `backend/app/services/vector_store_chroma_legacy.py` (or restore it via `git`).
2. **Signature compatibility:** `backend/app/services/indexing_service.py` passes `db=db` to `get_meeting_chunk_count(...)` and `atomic_replace_meeting_embeddings(...)`, whereas `vector_store_chroma_legacy.py` does not accept `db` in those two functions (`rag_service.py` and `meeting_service.py` already pass `db=db` to `search_similar_embeddings` and `delete_meeting_embeddings`, which `vector_store_chroma_legacy.py` accepts). After restoring `vector_store_service.py` from `vector_store_chroma_legacy.py`, add an unused `db: Any = None` parameter to `get_meeting_chunk_count` and `atomic_replace_meeting_embeddings` in `vector_store_service.py` (or remove `db=db` from those two call sites in `indexing_service.py`).
3. Restart the FastAPI backend so `indexing_service.py`, `rag_service.py`, and `meeting_service.py` route vector operations back to ChromaDB.
4. Do **not** drop `meeting_chunks` unless you intend to discard PostgreSQL vector data; keeping the table allows re-attempting or auditing the migration without data loss.

---

## 9. Known Limitations

- **PostgreSQL `float32` Precision:** `pgvector`'s `vector(384)` column stores 32-bit floats, whereas ChromaDB/Python lists may hold 64-bit floats; minor rounding at the 7th decimal place is expected.
- **Static Ownership Dependency:** Records whose `meeting_id` was already deleted from PostgreSQL `meetings` cannot satisfy the foreign key constraint and are reported as `invalid_records`.
- **Single-Collection Scope:** The script migrates only the configured `settings.CHROMA_COLLECTION_NAME` collection (`meeting_chunks`).
