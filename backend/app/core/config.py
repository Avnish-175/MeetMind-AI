from pathlib import Path
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    APP_NAME: str = "MeetMind AI"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = False
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    DATABASE_URL: str = "postgresql+psycopg://username:password@localhost:5432/meetmind_db"
    SECRET_KEY: str = ""
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    UPLOAD_DIR: str = str(PROJECT_ROOT / "storage" / "uploads")
    VIDEO_FRAMES_DIR: str = str(PROJECT_ROOT / "storage" / "frames")
    VIDEO_FRAME_INTERVAL_SECONDS: float = 10.0
    VIDEO_MAX_FRAMES: int = 30
    MAX_UPLOAD_SIZE_MB: int = 200
    FFMPEG_PATH: str = "ffmpeg"
    FFPROBE_PATH: str = "ffprobe"
    WHISPER_MODEL_SIZE: str = "small"
    WHISPER_DEVICE: str = "cpu"
    WHISPER_COMPUTE_TYPE: str = "int8"
    WHISPER_DOWNLOAD_ROOT: str | None = None
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "qwen2.5:1.5b"
    OLLAMA_VISION_MODEL: str = "qwen2.5vl:3b"
    VISION_MAX_IMAGE_DIMENSION: int = 1024
    VISION_MAX_FRAMES_TO_ANALYZE: int = 20
    VISION_REQUEST_TIMEOUT_SECONDS: float = 120.0
    VISION_SIMILARITY_THRESHOLD: float = 0.96
    FUSION_WINDOW_SECONDS: float = 60.0
    FUSION_SYNC_TOLERANCE_SECONDS: float = 10.0
    FUSION_MAX_SEGMENTS_PER_WINDOW: int = 20
    FUSION_MAX_OBSERVATIONS_PER_WINDOW: int = 10
    EMBEDDING_MODEL_NAME: str = "sentence-transformers/all-MiniLM-L6-v2"
    EMBEDDING_DIMENSION: int = 384
    EMBEDDING_DEVICE: str = "cpu"
    CHROMA_PERSIST_DIRECTORY: str = str(BACKEND_DIR / "storage" / "vector_db" / "chroma")
    CHROMA_COLLECTION_NAME: str = "meeting_chunks"

    @field_validator("CHROMA_PERSIST_DIRECTORY", mode="after")
    @classmethod
    def _resolve_chroma_persist_directory(cls, value: str) -> str:
        """Resolve relative CHROMA_PERSIST_DIRECTORY paths against BACKEND_DIR."""
        path = Path(value)
        if not path.is_absolute():
            return str((BACKEND_DIR / path).resolve())
        return str(path)
    RAG_CHUNK_SIZE: int = 800
    RAG_CHUNK_OVERLAP: int = 150
    RAG_TOP_K: int = 5
    RAG_MIN_SIMILARITY: float = 0.25
    RAG_VISUAL_TOP_K: int = 5
    RAG_FUSION_TOP_K: int = 5
    RAG_MAX_CONTEXT_CHARS: int = 10000
    APP_TIMEZONE: str = "Asia/Kolkata"

    model_config = SettingsConfigDict(
        env_file=(str(BACKEND_DIR / ".env"), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
