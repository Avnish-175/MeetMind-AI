# MeetMind AI

> **Understand. Organize. Act.**

**MeetMind AI** is a local-first, agentic multimodal meeting intelligence and productivity assistant. It transforms raw meeting audio and video recordings into structured transcripts, AI summaries, decisions, action items, visual frame insights, and grounded Q&A—while keeping sensitive data on your machine.

---

## Key Features

- **Live Meeting Capture & Incremental Transcription**: Stream live microphone audio or a shared Chrome/Edge browser meeting tab (Google Meet, Zoom, or Teams) over authenticated WebSockets with single-use tickets. Audio is normalized to 16 kHz mono PCM and transcribed incrementally in ~4-second overlapping windows using the shared local Faster-Whisper model, then saved as a standard WAV meeting and transcript upon finalization.
- **Record-Then-Upload & Media Upload**: Record meetings directly in the browser via the `MediaRecorder` API (start, pause, resume, stop, and audio playback preview) or upload existing audio/video files (`.mp3`, `.wav`, `.m4a`, `.ogg`, `.flac`, `.aac`, `.mp4`, `.webm`, `.mov`, `.mkv`, `.avi`) for processing.
- **Meeting Transcription**: Local speech-to-text powered by Faster-Whisper (`int8` CPU inference) with timestamped transcript segments.
- **AI Meeting Intelligence & NLP Insights**: Automated summaries, key points, decisions, action items, deadlines, unresolved questions, plus extracted keywords and named entities generated locally via Ollama and spaCy/NLP pipelines.
- **Visual Understanding & Multimodal Fusion**: Extracts video frames with FFmpeg, analyzes visual content with vision-language models, and fuses audio + visual context into unified multimodal insights.
- **Meeting-Aware & Cross-Meeting RAG Chat**: PostgreSQL + `pgvector` HNSW cosine vector search (`sentence-transformers/all-MiniLM-L6-v2`) with strict per-user isolation and grounded citations that link directly to transcript segments, video frames, and multimodal insights.
- **Agent Mode with Approval Workflows**: Read-only tools execute immediately; write actions (creating tasks, calendar events, or notes) remain pending in PostgreSQL until explicitly approved or rejected by the user.
- **Integrated Productivity Suite**: Dashboard overview, system settings with live Ollama model checks, and full CRUD for Tasks (with subtasks and priorities), Calendar Events, and Smart Notes—each linked to meetings and isolated per user.
- **Clean Meeting Deletion**: Deleting a meeting removes its database records (including `meeting_chunks` vector embeddings via `ON DELETE CASCADE`) alongside its stored media file and extracted video frames.

---

## Architecture

```mermaid
flowchart LR
    UI["React + JavaScript + Vite<br/>(Zustand / Tailwind CSS)"] -->|REST + JWT| API["FastAPI Backend<br/>(/api/v1/*)"]
    API --> PG["PostgreSQL + pgvector<br/>(Users, Meetings, Vector RAG, Tasks, Calendar, Notes, Agent Actions)"]
    API --> Media["FFmpeg + Faster-Whisper<br/>(Audio & Frame Extraction)"]
    API --> Ollama["Ollama<br/>(qwen2.5:1.5b & qwen2.5vl:3b)"]
```

---

## Technology Stack

- **Backend**: Python 3.12+, FastAPI, Uvicorn, SQLAlchemy 2.0, Alembic, Pydantic v2
- **Frontend**: React 19, TypeScript, Vite, Tailwind CSS, Zustand, React Router, Axios
- **Databases**: PostgreSQL 15+ with `pgvector` extension (relational + HNSW cosine vector store)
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
- **PostgreSQL 15+** running locally with the **`pgvector`** extension (`>= 0.5.0` for HNSW index support)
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

- **Live Transcription Latency (Windowed Faster-Whisper)**: Live Meeting mode buffers 16 kHz mono PCM audio into ~4-second overlapping windows and runs local Faster-Whisper (`small`, `int8` CPU) incrementally. Expect a few seconds of latency per update rather than word-by-word streaming ASR.
- **Live Transcription vs. Post-Meeting AI Analysis**: Live sessions focus solely on audio capture and incremental transcription so CPU/RAM stay within 8 GB laptop limits. Full AI summaries, key points, decisions, action items, NLP insights, and `pgvector` RAG indexing are triggered only after you stop and finalize the session.
- **External Meeting Capture Limitations**: Browser-tab capture uses `getDisplayMedia` in Chrome or Edge. You must explicitly select your Google Meet, Zoom, or Teams browser tab and enable **"Share tab audio"** (tab audio availability depends on browser and OS support). MeetMind AI does **not** connect bots or use automatic Google Meet/Zoom/Teams API integrations.
- **Browser Permissions & Context**: Both live capture and record-then-upload require a secure context (`localhost` or HTTPS) and explicit browser microphone/screen-share permissions.
- **Single-Node Session State**: Live session state and WebSocket tickets are process-local in the FastAPI backend (designed for single-node local deployment without Redis).
- **No Speaker Diarization or Sentiment Analysis**: Transcripts are segmented by timestamp without speaker separation or sentiment scoring in this release.
- **Local AI Hardware**: Running `qwen2.5:1.5b`, `qwen2.5vl:3b`, and Faster-Whisper (`small`, `int8`) locally requires at least **8–16 GB RAM**; vision-language frame analysis is significantly faster with a dedicated GPU.
- **Single-Node Local Storage**: Uploaded media, recorded WAVs, and extracted frames are stored on the local filesystem under `storage/` (excluded from Git tracking), while transcript chunk embeddings are stored in PostgreSQL (`meeting_chunks` table).
- **Offline/Local Inference**: Analysis quality and latency depend on the locally pulled Ollama models.
