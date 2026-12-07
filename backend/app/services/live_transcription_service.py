from dataclasses import dataclass
import logging
from pathlib import Path
import re
import tempfile
from typing import Any
import wave

from app.services.transcription_service import (
    TranscriptionError,
    _get_whisper_model,
    _inference_lock,
)

logger = logging.getLogger(__name__)

LIVE_SAMPLE_RATE = 16000
LIVE_CHANNELS = 1
LIVE_SAMPLE_WIDTH_BYTES = 2  # 16-bit signed PCM
LIVE_BYTES_PER_SECOND = LIVE_SAMPLE_RATE * LIVE_CHANNELS * LIVE_SAMPLE_WIDTH_BYTES

# Windowing parameters tuned for 8 GB RAM CPU inference
WINDOW_TRIGGER_SECONDS = 4.0
WINDOW_OVERLAP_SECONDS = 1.5
WINDOW_TRIGGER_BYTES = int(WINDOW_TRIGGER_SECONDS * LIVE_BYTES_PER_SECOND)
WINDOW_OVERLAP_BYTES = int(WINDOW_OVERLAP_SECONDS * LIVE_BYTES_PER_SECOND)


@dataclass(frozen=True)
class IncrementalTranscriptionOutput:
    """Result of transcribing an incremental audio window."""

    new_segments: list[dict[str, Any]]
    language: str | None
    language_probability: float | None
    model_name: str
    processed_until_byte: int


def write_pcm_to_wav(pcm_bytes: bytes, wav_path: Path) -> None:
    """Write raw mono 16 kHz 16-bit signed PCM bytes into a valid WAV file."""
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(LIVE_CHANNELS)
        wf.setsampwidth(LIVE_SAMPLE_WIDTH_BYTES)
        wf.setframerate(LIVE_SAMPLE_RATE)
        wf.writeframes(pcm_bytes)


def copy_pcm_file_to_wav(pcm_path: Path, wav_path: Path) -> int:
    """Stream a raw PCM file into a standard WAV file and return total audio bytes."""
    total_bytes = 0
    with pcm_path.open("rb") as src, wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(LIVE_CHANNELS)
        wf.setsampwidth(LIVE_SAMPLE_WIDTH_BYTES)
        wf.setframerate(LIVE_SAMPLE_RATE)
        while True:
            chunk = src.read(64 * 1024)
            if not chunk:
                break
            total_bytes += len(chunk)
            wf.writeframes(chunk)
    return total_bytes


def _normalize_word(word: str) -> str:
    return re.sub(r"[^\w']", "", word.lower())


def _deduplicate_leading_overlap(previous_text: str, new_text: str) -> str:
    """Trim overlapping leading words in new_text that repeat the end of previous_text."""
    prev_words = previous_text.split()
    new_words = new_text.split()
    if not prev_words or not new_words:
        return new_text.strip()

    max_overlap = min(len(prev_words), len(new_words), 8)
    for overlap_len in range(max_overlap, 1, -1):
        prev_tail = [_normalize_word(w) for w in prev_words[-overlap_len:]]
        new_head = [_normalize_word(w) for w in new_words[:overlap_len]]
        if prev_tail == new_head and any(prev_tail):
            trimmed = " ".join(new_words[overlap_len:]).strip()
            return trimmed
    return new_text.strip()


def transcribe_pcm_window(
    pcm_path: Path,
    last_processed_byte: int,
    target_end_byte: int,
    next_segment_id: int,
    previous_tail_text: str = "",
) -> IncrementalTranscriptionOutput:
    """Transcribe a slice of a growing 16 kHz mono PCM file using the shared Whisper model.

    Uses a short overlap window before `last_processed_byte` for acoustic context,
    maps segment timestamps to global session time, and filters duplicate overlap text.
    """
    if target_end_byte <= last_processed_byte:
        _, model_name = _get_whisper_model()
        return IncrementalTranscriptionOutput(
            new_segments=[],
            language=None,
            language_probability=None,
            model_name=model_name,
            processed_until_byte=last_processed_byte,
        )

    # Align byte offsets to 2-byte sample boundaries
    aligned_end = target_end_byte - (target_end_byte % LIVE_SAMPLE_WIDTH_BYTES)
    raw_start = max(0, last_processed_byte - WINDOW_OVERLAP_BYTES)
    aligned_start = raw_start - (raw_start % LIVE_SAMPLE_WIDTH_BYTES)
    bytes_to_read = aligned_end - aligned_start

    if bytes_to_read <= 0:
        _, model_name = _get_whisper_model()
        return IncrementalTranscriptionOutput(
            new_segments=[],
            language=None,
            language_probability=None,
            model_name=model_name,
            processed_until_byte=last_processed_byte,
        )

    with pcm_path.open("rb") as f:
        f.seek(aligned_start)
        pcm_slice = f.read(bytes_to_read)

    if not pcm_slice:
        _, model_name = _get_whisper_model()
        return IncrementalTranscriptionOutput(
            new_segments=[],
            language=None,
            language_probability=None,
            model_name=model_name,
            processed_until_byte=last_processed_byte,
        )

    model, model_name = _get_whisper_model()
    window_start_sec = aligned_start / LIVE_BYTES_PER_SECOND
    commit_boundary_sec = last_processed_byte / LIVE_BYTES_PER_SECOND

    with tempfile.TemporaryDirectory(prefix="meetmind_live_win_") as temp_dir:
        wav_path = Path(temp_dir) / "window.wav"
        write_pcm_to_wav(pcm_slice, wav_path)

        try:
            with _inference_lock:
                raw_segments, info = model.transcribe(
                    str(wav_path),
                    beam_size=1,
                    vad_filter=True,
                )

                new_segments: list[dict[str, Any]] = []
                running_id = next_segment_id
                running_prev_text = previous_tail_text

                for seg in raw_segments:
                    text = (seg.text or "").strip()
                    if not text:
                        continue

                    global_start = round(window_start_sec + float(seg.start), 3)
                    global_end = round(window_start_sec + float(seg.end), 3)
                    midpoint = (global_start + global_end) / 2.0

                    # Skip segments that belong to the already-committed overlap region
                    if last_processed_byte > 0 and midpoint <= (commit_boundary_sec - 0.15):
                        continue

                    if running_prev_text:
                        text = _deduplicate_leading_overlap(running_prev_text, text)
                        if not text:
                            continue

                    new_segments.append(
                        {
                            "id": running_id,
                            "start": max(0.0, global_start),
                            "end": max(global_start, global_end),
                            "text": text,
                        }
                    )
                    running_id += 1
                    running_prev_text = text

                language = getattr(info, "language", None)
                raw_prob = getattr(info, "language_probability", None)
                language_probability = (
                    round(float(raw_prob), 4) if raw_prob is not None else None
                )
        except TranscriptionError:
            raise
        except Exception as exc:
            logger.error("Incremental Whisper transcription failed: %s", exc, exc_info=True)
            raise TranscriptionError("Incremental live transcription failed.") from exc

    return IncrementalTranscriptionOutput(
        new_segments=new_segments,
        language=language,
        language_probability=language_probability,
        model_name=model_name,
        processed_until_byte=aligned_end,
    )
