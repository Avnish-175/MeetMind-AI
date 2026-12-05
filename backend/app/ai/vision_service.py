import base64
import json
import logging
from typing import Any

import httpx

from app.ai.llm_service import (
    LLMServiceError,
    OllamaConnectionError,
    OllamaModelNotFoundError,
    _clean_json_output,
)
from app.core.config import settings

logger = logging.getLogger(__name__)

ALLOWED_CONTENT_TYPES = {
    "slide",
    "chart",
    "diagram",
    "document",
    "whiteboard",
    "screen_share",
    "video_call",
    "other",
}

VISION_SYSTEM_PROMPT = """You are a precise visual meeting analyst for MeetMind AI.
Inspect the provided video frame from a recorded meeting and describe ONLY what is clearly visible.

Rules:
1. Be concise, factual, and objective.
2. Identify presentation slides, charts, diagrams, documents, whiteboards, code/screen shares, or video call layouts when clearly visible.
3. Transcribe ONLY text that is clearly legible. NEVER guess, invent, or extrapolate blurry or unreadable text.
4. Separate any uncertain or partially obscured visual interpretations into `uncertain_interpretations`.
5. Respond strictly with valid JSON matching this schema:
{
  "observation": "Concise 1-3 sentence factual description of the frame.",
  "content_type": "slide | chart | diagram | document | whiteboard | screen_share | video_call | other",
  "visible_elements": ["Short factual items or clearly legible headings/labels"],
  "uncertain_interpretations": ["Any ambiguous or partially readable items, or empty list"]
}"""


def _model_matches(configured_model: str, available_names: set[str]) -> bool:
    """Check whether configured_model matches an installed Ollama model tag."""
    if configured_model in available_names:
        return True
    if ":" not in configured_model and f"{configured_model}:latest" in available_names:
        return True
    base_configured = configured_model.split(":", 1)[0]
    if configured_model.endswith(":latest") and base_configured in available_names:
        return True
    return False


async def check_ollama_vision_model_available(
    model: str | None = None,
    base_url: str | None = None,
) -> str:
    """Verify Ollama is reachable and the configured vision model is pulled."""
    resolved_model = (model or settings.OLLAMA_VISION_MODEL).strip()
    if not resolved_model:
        raise OllamaModelNotFoundError(
            "No Ollama vision model is configured. Set OLLAMA_VISION_MODEL in settings."
        )

    resolved_base_url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
    tags_url = f"{resolved_base_url}/api/tags"

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(tags_url)
    except httpx.ConnectError as exc:
        raise OllamaConnectionError(
            f"Could not connect to local Ollama service at {resolved_base_url}. Ensure Ollama is running."
        ) from exc
    except httpx.TimeoutException as exc:
        raise OllamaConnectionError(
            f"Timed out checking Ollama availability at {resolved_base_url}."
        ) from exc
    except httpx.HTTPError as exc:
        raise LLMServiceError(
            f"Failed to query Ollama models at {resolved_base_url}: {exc}"
        ) from exc

    if response.status_code != 200:
        raise LLMServiceError(
            f"Ollama model check returned status {response.status_code}: {response.text[:200]}"
        )

    try:
        payload = response.json()
    except ValueError as exc:
        raise LLMServiceError("Invalid JSON response from Ollama /api/tags.") from exc

    models = payload.get("models") or []
    available_names = {
        str(item.get("name", "")).strip()
        for item in models
        if isinstance(item, dict) and item.get("name")
    }

    if not _model_matches(resolved_model, available_names):
        raise OllamaModelNotFoundError(
            f"Ollama vision model '{resolved_model}' is not installed locally. "
            f"Pull it with 'ollama pull {resolved_model}' or update OLLAMA_VISION_MODEL."
        )

    return resolved_model


def _parse_vision_response(raw_content: str, resolved_model: str) -> dict[str, Any]:
    """Parse structured JSON from the vision model with a safe plain-text fallback."""
    cleaned = _clean_json_output(raw_content)
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        text = raw_content.strip()
        return {
            "observation": text[:2000] if text else "Visual frame inspected.",
            "visual_details": {
                "content_type": "other",
                "visible_elements": [],
                "uncertain_interpretations": [],
                "model_name": resolved_model,
                "structured_parse": False,
            },
        }

    if not isinstance(parsed, dict):
        return {
            "observation": str(parsed)[:2000],
            "visual_details": {
                "content_type": "other",
                "visible_elements": [],
                "uncertain_interpretations": [],
                "model_name": resolved_model,
                "structured_parse": False,
            },
        }

    observation = str(parsed.get("observation") or "").strip()
    if not observation:
        observation = "Visual frame inspected."

    raw_type = str(parsed.get("content_type") or "other").strip().lower()
    content_type = raw_type if raw_type in ALLOWED_CONTENT_TYPES else "other"

    raw_elements = parsed.get("visible_elements")
    visible_elements = (
        [str(item).strip() for item in raw_elements if str(item).strip()][:15]
        if isinstance(raw_elements, list)
        else []
    )

    raw_uncertain = parsed.get("uncertain_interpretations")
    uncertain_interpretations = (
        [str(item).strip() for item in raw_uncertain if str(item).strip()][:10]
        if isinstance(raw_uncertain, list)
        else []
    )

    return {
        "observation": observation[:2000],
        "visual_details": {
            "content_type": content_type,
            "visible_elements": visible_elements,
            "uncertain_interpretations": uncertain_interpretations,
            "model_name": resolved_model,
            "structured_parse": True,
        },
    }


async def analyze_frame_with_ollama_vision(
    image_bytes: bytes,
    timestamp_seconds: float,
    model: str | None = None,
    base_url: str | None = None,
    timeout_seconds: float | None = None,
) -> dict[str, Any]:
    """Analyze a single frame image using the configured local Ollama vision model."""
    resolved_model = (model or settings.OLLAMA_VISION_MODEL).strip()
    resolved_base_url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
    resolved_timeout = float(
        timeout_seconds
        if timeout_seconds is not None
        else settings.VISION_REQUEST_TIMEOUT_SECONDS
    )

    encoded_image = base64.b64encode(image_bytes).decode("ascii")
    endpoint = f"{resolved_base_url}/api/chat"
    user_prompt = (
        f"Analyze this meeting video frame captured at {timestamp_seconds:.2f} seconds. "
        "Describe only clearly visible content and return JSON."
    )
    payload = {
        "model": resolved_model,
        "messages": [
            {"role": "system", "content": VISION_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": user_prompt,
                "images": [encoded_image],
            },
        ],
        "stream": False,
        "format": "json",
        "options": {
            "temperature": 0.1,
        },
    }

    try:
        async with httpx.AsyncClient(timeout=resolved_timeout) as client:
            response = await client.post(endpoint, json=payload)
    except httpx.ConnectError as exc:
        raise OllamaConnectionError(
            f"Could not connect to local Ollama service at {resolved_base_url}."
        ) from exc
    except httpx.TimeoutException as exc:
        raise LLMServiceError(
            f"Ollama vision inference timed out after {resolved_timeout:.0f} seconds."
        ) from exc
    except httpx.HTTPError as exc:
        raise LLMServiceError(f"Ollama vision request failed: {exc}") from exc

    if response.status_code == 404:
        raise OllamaModelNotFoundError(
            f"Ollama vision model '{resolved_model}' was not found. "
            f"Pull it with 'ollama pull {resolved_model}'."
        )
    if response.status_code != 200:
        raise LLMServiceError(
            f"Ollama vision returned status {response.status_code}: {response.text[:200]}"
        )

    try:
        data = response.json()
        content = (data.get("message") or {}).get("content", "")
    except Exception as exc:
        raise LLMServiceError(f"Failed to read Ollama vision response: {exc}") from exc

    if not content or not str(content).strip():
        raise LLMServiceError("Ollama vision model returned an empty response.")

    return _parse_vision_response(str(content), resolved_model)
