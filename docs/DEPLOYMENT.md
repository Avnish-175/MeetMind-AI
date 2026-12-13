# MeetMind AI — Deployment Readiness Guide

## 1. Environment Variables & Secrets
Copy the example environment files and configure them for your environment:
- Backend: `backend/.env` (from `backend/.env.example`)
- Frontend: `frontend/.env` (from `frontend/.env.example`)

### Required Backend Settings
- `SECRET_KEY`: Generate a strong random secret (e.g., `python -c "import secrets; print(secrets.token_urlsafe(32))"`). The backend refuses to sign/verify JWTs if `SECRET_KEY` is empty.
- `DATABASE_URL`: PostgreSQL connection string (e.g., `postgresql+psycopg://postgres:<password>@localhost:5432/meetmind_db`).
- `CORS_ORIGINS`: JSON array of allowed frontend origins (defaults to `["http://localhost:5173", "http://127.0.0.1:5173"]`).
- `DEBUG`: Keep `False` in production.

## 2. Database & Migrations
- Ensure PostgreSQL is running with the `pgvector` extension (`>= 0.5.0`) available and the target database (`meetmind_db`) exists.
- Run Alembic migrations from `backend/`:
  ```powershell
  alembic upgrade head
  ```
- Verify database health via `GET /health/database`.

## 3. Local AI & Media Dependencies
- **FFmpeg & FFprobe**: Must be installed and available on `PATH` (or configured via `FFMPEG_PATH` / `FFPROBE_PATH`).
- **Ollama**: Must be running locally (`OLLAMA_BASE_URL`, default `http://localhost:11434`) with the configured models pulled:
  - Text/Agent model: `qwen2.5:1.5b` (`OLLAMA_MODEL`)
  - Vision model: `qwen2.5vl:3b` (`OLLAMA_VISION_MODEL`)
- **Faster-Whisper**: Configured for CPU `int8` (`WHISPER_MODEL_SIZE=small`, `WHISPER_DEVICE=cpu`, `WHISPER_COMPUTE_TYPE=int8`) to fit within 8 GB RAM alongside Ollama.
- **Vector Storage (`pgvector`)**: Stored in PostgreSQL (`meeting_chunks` table with 384-dim `vector` column and HNSW cosine index). ChromaDB is no longer part of the active runtime architecture.

## 4. Storage & Git Hygiene
- Uploaded media and extracted frames are stored under `storage/` and excluded from Git via `.gitignore`.
- Never commit `.env` files or `*.db`/`*.sqlite` files.
