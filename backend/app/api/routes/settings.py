import httpx
from fastapi import APIRouter, Depends, status
from pydantic import BaseModel

from app.api.dependencies.auth import get_current_user
from app.core.config import settings
from app.models.user import User

router = APIRouter(prefix="/api/v1/settings", tags=["Settings"])


class OllamaStatusResponse(BaseModel):
    """Live Ollama daemon connectivity and model availability."""

    connected: bool
    base_url: str
    available_models: list[str]
    chat_model_available: bool
    vision_model_available: bool
    error: str | None = None


class SystemSettingsResponse(BaseModel):
    """Configured local-first AI and workspace settings."""

    app_name: str
    app_version: str
    app_timezone: str
    llm_provider: str
    ollama_base_url: str
    ollama_model: str
    ollama_vision_model: str
    whisper_model_size: str
    whisper_device: str
    embedding_model_name: str
    max_upload_size_mb: int
    ollama_status: OllamaStatusResponse


def _model_matches(configured: str, available: list[str]) -> bool:
    target = configured.strip().lower()
    if not target:
        return False
    for name in available:
        lowered = name.strip().lower()
        if lowered == target or lowered.split(":")[0] == target:
            return True
    return False


async def _check_ollama_status() -> OllamaStatusResponse:
    base_url = settings.OLLAMA_BASE_URL.rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{base_url}/api/tags")
            resp.raise_for_status()
            data = resp.json()
            models = [
                str(m.get("name"))
                for m in data.get("models", [])
                if isinstance(m, dict) and m.get("name")
            ]
            return OllamaStatusResponse(
                connected=True,
                base_url=base_url,
                available_models=models,
                chat_model_available=_model_matches(settings.OLLAMA_MODEL, models),
                vision_model_available=_model_matches(settings.OLLAMA_VISION_MODEL, models),
                error=None,
            )
    except httpx.ConnectError:
        return OllamaStatusResponse(
            connected=False,
            base_url=base_url,
            available_models=[],
            chat_model_available=False,
            vision_model_available=False,
            error="Unable to connect to local Ollama daemon.",
        )
    except Exception as exc:
        return OllamaStatusResponse(
            connected=False,
            base_url=base_url,
            available_models=[],
            chat_model_available=False,
            vision_model_available=False,
            error=f"Ollama check failed: {exc}",
        )


@router.get(
    "",
    response_model=SystemSettingsResponse,
    status_code=status.HTTP_200_OK,
)
async def get_system_settings(
    _current_user: User = Depends(get_current_user),
) -> SystemSettingsResponse:
    """Return configured local AI settings and live Ollama model status."""
    ollama_status = await _check_ollama_status()
    return SystemSettingsResponse(
        app_name=settings.APP_NAME,
        app_version=settings.APP_VERSION,
        app_timezone=settings.APP_TIMEZONE,
        llm_provider="Ollama (Local)",
        ollama_base_url=settings.OLLAMA_BASE_URL,
        ollama_model=settings.OLLAMA_MODEL,
        ollama_vision_model=settings.OLLAMA_VISION_MODEL,
        whisper_model_size=settings.WHISPER_MODEL_SIZE,
        whisper_device=settings.WHISPER_DEVICE,
        embedding_model_name=settings.EMBEDDING_MODEL_NAME,
        max_upload_size_mb=settings.MAX_UPLOAD_SIZE_MB,
        ollama_status=ollama_status,
    )
