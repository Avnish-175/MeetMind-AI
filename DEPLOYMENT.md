# MeetMind AI — Deployment Guide

## 1. Environment Variables & Secrets
Configure environment files from their examples before starting:
- Backend: `backend/.env` (from `backend/.env.example`)
- Frontend: `frontend/.env` (from `frontend/.env.example`)

Key backend settings:
- `SECRET_KEY`: Generate a strong random secret (e.g., `python -c "import secrets; print(secrets.token_urlsafe(32))"`).
- `DATABASE_URL`: PostgreSQL connection string (`postgresql+psycopg://postgres:<password>@localhost:5432/meetmind_db`).
- `CORS_ORIGINS`: JSON array of allowed frontend origins (defaults to `["http://localhost:5173","http://127.0.0.1:5173"]`).
- `DEBUG`: Keep `False` in production.

## 2. Database & Migrations
Ensure PostgreSQL is running with the `pgvector` extension (`>= 0.5.0`) available, then apply migrations from `backend/`:
```powershell
alembic upgrade head
```
Verify connectivity via `GET /health/database`.

## 3. Local AI & Media Dependencies
- **FFmpeg / FFprobe**: Installed and on `PATH` (or set `FFMPEG_PATH` / `FFPROBE_PATH`).
- **Ollama**: Running locally (`OLLAMA_BASE_URL=http://localhost:11434`) with `qwen2.5:1.5b` and `qwen2.5vl:3b` pulled.
- **Faster-Whisper**: Configured for CPU `int8` (`WHISPER_MODEL_SIZE=small`, `WHISPER_DEVICE=cpu`, `WHISPER_COMPUTE_TYPE=int8`).
- **Vector Storage (`pgvector`)**: Stored in PostgreSQL (`meeting_chunks` table with 384-dim `vector` column and HNSW cosine index).
