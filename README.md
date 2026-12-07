# MeetMind AI

> **Understand. Organize. Act.**

**MeetMind AI** is a local-first, agentic multimodal meeting intelligence and productivity assistant. It transforms raw meeting audio and video recordings into structured transcripts, AI summaries, decisions, action items, visual frame insights, and grounded Q&A—while keeping sensitive data on your machine.

---

## Key Features

- **Microphone Recording & Media Upload**: Record meetings directly in the browser via the `MediaRecorder` API (start, pause, resume, stop, and audio playback preview) or upload existing audio/video files (`.mp3`, `.wav`, `.m4a`, `.ogg`, `.flac`, `.aac`, `.mp4`, `.webm`, `.mov`, `.mkv`, `.avi`) for processing.
- **Meeting Transcription**: Local speech-to-text powered by Faster-Whisper (`int8` CPU inference) with timestamped transcript segments.
- **AI Meeting Intelligence & NLP Insights**: Automated summaries, key points, decisions, action items, deadlines, unresolved questions, plus extracted keywords and named entities generated locally via Ollama and spaCy/NLP pipelines.
- **Visual Understanding & Multimodal Fusion**: Extracts video frames with FFmpeg, analyzes visual content with vision-language models, and fuses audio + visual context into unified multimodal insights.
- **Meeting-Aware & Cross-Meeting RAG Chat**: Embedded ChromaDB vector search (`sentence-transformers/all-MiniLM-L6-v2`) with strict per-user isolation and grounded citations that link directly to transcript segments, video frames, and multimodal insights.
- **Agent Mode with Approval Workflows**: Read-only tools execute immediately; write actions (creating tasks, calendar events, or notes) remain pending in PostgreSQL until explicitly approved or rejected by the user.
- **Integrated Productivity Suite**: Dashboard overview, system settings with live Ollama model checks, and full CRUD for Tasks (with subtasks and priorities), Calendar Events, and Smart Notes—each linked to meetings and isolated per user.
- **Clean Meeting Deletion**: Deleting a meeting removes its database records alongside its stored media file, extracted video frames, and ChromaDB vector embeddings.

---

## Architecture

```mermaid
flowchart LR
    UI["React + TypeScript + Vite<br/>(Zustand / Tailwind CSS)"] -->|REST + JWT| API["FastAPI Backend<br/>(/api/v1/*)"]
    API --> PG["PostgreSQL<br/>(Users, Meetings, Tasks, Calendar, Notes, Agent Actions)"]
    API --> Chroma["ChromaDB<br/>(User-Scoped Vector RAG)"]
    API --> Media["FFmpeg + Faster-Whisper<br/>(Audio & Frame Extraction)"]
    API --> Ollama["Ollama<br/>(qwen2.5:1.5b & qwen2.5vl:3b)"]
```

---

## Technology Stack

- **Backend**: Python 3.12+, FastAPI, Uvicorn, SQLAlchemy 2.0, Alembic, Pydantic v2
- **Frontend**: React 19, TypeScript, Vite, Tailwind CSS, Zustand, React Router, Axios
- **Databases**: PostgreSQL (relational), ChromaDB (embedded local vector store)
- **Local AI & Media**: Faster-Whisper, Sentence Transformers (`all-MiniLM-L6-v2`), Ollama (`qwen2.5:1.5b`, `qwen2.5vl:3b`), FFmpeg / FFprobe

---

## Project Structure

```text
MeetMind-AI/
├── backend/
│   ├── app/
│   │   ├── ai/             # Agent service, tool executor, NLP & vision pipelines
│   │   ├── api/            # Versioned FastAPI routes and auth dependencies
│   │   ├── core/           # Configuration, settings, JWT security
│   │   ├── database/       # SQLAlchemy session, base, Alembic migrations
│   │   ├── models/         # SQLAlchemy 2.0 ORM models
│   │   ├── schemas/        # Pydantic request/response schemas
│   │   ├── services/       # Business logic for meetings, RAG, productivity
│   │   └── main.py         # FastAPI application entry point
│   ├── tests/              # Pytest regression test suite (isolated SQLite)
│   ├── .env.example        # Backend environment template
│   └── requirements.txt    # Python dependencies
├── frontend/
│   ├── src/
│   │   ├── components/     # UI components (meetings, chat, agent, productivity)
│   │   ├── pages/          # Route pages (Dashboard, Meetings, Tasks, Calendar, Notes)
│   │   ├── services/       # Axios API clients
│   │   ├── store/          # Zustand state stores
│   │   └── types/          # TypeScript interfaces
│   ├── .env.example        # Frontend environment template
│   └── package.json        # Node dependencies and scripts
├── storage/                # Local runtime storage (gitignored except .gitkeep)
│   ├── uploads/
│   ├── audio/
│   ├── frames/
│   ├── processed/
│   └── vector_db/
├── DEPLOYMENT.md           # Deployment & environment reference
└── README.md
```

---

## Prerequisites (Windows)

- **Python 3.12+**
- **Node.js 20+** and `npm`
- **PostgreSQL 15+** running locally
- **FFmpeg / FFprobe** installed and available on `PATH` (or configured via `FFMPEG_PATH` / `FFPROBE_PATH`)
- **Ollama** installed and running locally (`http://localhost:11434`)

---

## Setup & Installation

### 1. Clone and Configure Environment Variables

Copy the example environment files and fill in your local values (never commit `.env` files):

```powershell
copy backend\.env.example backend\.env
copy frontend\.env.example frontend\.env
```

Key `backend/.env` settings:
- `SECRET_KEY`: Strong random secret (`python -c "import secrets; print(secrets.token_urlsafe(32))"`)
- `DATABASE_URL`: `postgresql+psycopg://postgres:<password>@localhost:5432/meetmind_db`
- `OLLAMA_BASE_URL`: `http://localhost:11434`

### 2. Pull Required Ollama Models

```powershell
ollama pull qwen2.5:1.5b
ollama pull qwen2.5vl:3b
```

### 3. Install Backend Dependencies & Run Migrations

```powershell
pip install -r backend/requirements.txt
cd backend
alembic upgrade head
```

### 4. Install Frontend Dependencies

```powershell
cd frontend
npm install
```

---

## Running the Application

### Start Backend

From `backend/`:

```powershell
uvicorn app.main:app --reload --port 8000
```

- **Swagger API Docs**: `http://127.0.0.1:8000/docs`
- **Health Check**: `http://127.0.0.1:8000/health`
- **Database Health**: `http://127.0.0.1:8000/health/database`

### Start Frontend

From `frontend/`:

```powershell
npm run dev
```

The frontend runs at `http://localhost:5173`.

---

## Current Limitations & Hardware Requirements

- **Record-Then-Upload Audio**: Browser microphone recording captures audio locally and uploads it upon completion to reuse the standard FFmpeg + Faster-Whisper pipeline; real-time streaming transcription is not implemented.
- **Browser Recording Requirements**: In-browser microphone recording requires a browser supporting the `MediaRecorder` API and a secure context (`localhost` or HTTPS).
- **No Speaker Diarization or Sentiment Analysis**: Transcripts are segmented by timestamp without speaker separation or sentiment scoring in this release.
- **Local AI Hardware**: Running `qwen2.5:1.5b`, `qwen2.5vl:3b`, and Faster-Whisper (`small`, `int8`) locally requires at least **8–16 GB RAM**; vision-language frame analysis is significantly faster with a dedicated GPU.
- **Single-Node Local Storage**: Uploaded media, extracted frames, and ChromaDB embeddings are stored on the local filesystem under `storage/` (or `backend/storage/` depending on working directory) and are excluded from Git tracking.
- **Offline/Local Inference**: Analysis quality and latency depend on the locally pulled Ollama models.
