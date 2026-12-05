from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
import logging
from pathlib import Path
import shutil
import subprocess
import tempfile
import uuid

from app.core.config import PROJECT_ROOT, settings
from app.services.storage_service import ALLOWED_MEDIA_FORMATS

logger = logging.getLogger(__name__)

FFMPEG_TIMEOUT_SECONDS = 600
WAV_HEADER_MIN_BYTES = 44


class MediaProcessingError(Exception):
    """Raised when media validation or FFmpeg audio extraction fails."""


def _resolve_ffmpeg_executable() -> str:
    """Resolve and verify the configured FFmpeg binary path."""
    configured = (settings.FFMPEG_PATH or "ffmpeg").strip()
    if not configured:
        configured = "ffmpeg"

    resolved = shutil.which(configured)
    if resolved is None:
        raise MediaProcessingError(
            "FFmpeg executable was not found. Install FFmpeg and set FFMPEG_PATH."
        )
    return resolved


def resolve_stored_media_path(storage_path: str) -> Path:
    """Resolve a stored media path and guard against path traversal."""
    if not storage_path or "\x00" in storage_path:
        raise MediaProcessingError("Invalid media storage path.")

    upload_dir = Path(settings.UPLOAD_DIR).resolve()
    candidate = Path(storage_path)
    resolved = (
        candidate.resolve()
        if candidate.is_absolute()
        else (PROJECT_ROOT / candidate).resolve()
    )

    if resolved.parent != upload_dir:
        raise MediaProcessingError("Media path is outside the allowed upload directory.")

    if not resolved.is_file():
        raise MediaProcessingError("Uploaded media file could not be found on disk.")

    if resolved.suffix.lower() not in ALLOWED_MEDIA_FORMATS:
        raise MediaProcessingError("Unsupported media file extension.")

    return resolved


@contextmanager
def extract_normalized_audio(storage_path: str) -> Iterator[Path]:
    """Extract and normalize meeting media to mono 16 kHz WAV in a temporary directory.

    The original uploaded file is preserved, and temporary files are always removed
    when the context exits.
    """
    source_path = resolve_stored_media_path(storage_path)
    ffmpeg_executable = _resolve_ffmpeg_executable()

    with tempfile.TemporaryDirectory(prefix="meetmind_audio_") as temp_dir:
        output_wav_path = Path(temp_dir) / f"{source_path.stem}_16k_mono.wav"
        command = [
            ffmpeg_executable,
            "-y",
            "-nostdin",
            "-i",
            str(source_path),
            "-vn",
            "-acodec",
            "pcm_s16le",
            "-ar",
            "16000",
            "-ac",
            "1",
            str(output_wav_path),
        ]

        logger.info(
            "Starting FFmpeg audio extraction for source '%s' to '%s'",
            source_path.name,
            output_wav_path.name,
        )

        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                shell=False,
                timeout=FFMPEG_TIMEOUT_SECONDS,
                check=False,
            )
            logger.info(
                "FFmpeg audio extraction completed for '%s' with return code %d",
                source_path.name,
                result.returncode,
            )
        except FileNotFoundError as exc:
            logger.error(
                "FFmpeg audio extraction failed: executable not found at '%s'",
                ffmpeg_executable,
                exc_info=True,
            )
            raise MediaProcessingError(
                "FFmpeg executable was not found. Install FFmpeg and set FFMPEG_PATH."
            ) from exc
        except subprocess.TimeoutExpired as exc:
            logger.error(
                "FFmpeg audio extraction timed out after %d seconds for '%s'",
                FFMPEG_TIMEOUT_SECONDS,
                source_path.name,
                exc_info=True,
            )
            raise MediaProcessingError(
                "Media audio extraction timed out while running FFmpeg."
            ) from exc
        except OSError as exc:
            logger.error(
                "FFmpeg audio extraction failed to execute for '%s': %s",
                source_path.name,
                exc,
                exc_info=True,
            )
            raise MediaProcessingError(
                "Failed to execute FFmpeg for media audio extraction."
            ) from exc

        if result.returncode != 0:
            stderr_lower = (result.stderr or "").lower()
            logger.error(
                "FFmpeg audio extraction failed for '%s' (exit code %d). Stderr: %s",
                source_path.name,
                result.returncode,
                (result.stderr or "").strip(),
            )
            if "does not contain any stream" in stderr_lower or "no audio" in stderr_lower:
                raise MediaProcessingError(
                    "The uploaded media file does not contain an audio stream."
                )
            raise MediaProcessingError(
                "FFmpeg failed to extract audio from the media file. The file may be corrupt or unsupported."
            )

        if not output_wav_path.is_file() or output_wav_path.stat().st_size <= WAV_HEADER_MIN_BYTES:
            logger.error(
                "Extracted audio file '%s' is missing or smaller than WAV header minimum size",
                output_wav_path.name,
            )
            raise MediaProcessingError(
                "Extracted audio output is empty or invalid."
            )

        yield output_wav_path


ALLOWED_FRAME_EXTENSIONS = {".jpg", ".jpeg", ".png"}


@dataclass(frozen=True)
class ExtractedFrameInfo:
    """Metadata for a single extracted video frame stored on disk."""

    frame_index: int
    timestamp_seconds: float
    image_path: str


@dataclass(frozen=True)
class VideoFrameExtractionResult:
    """Result returned after extracting representative frames from a video."""

    frames: list[ExtractedFrameInfo]
    duration_seconds: float | None
    effective_interval_seconds: float


def _get_frames_root_dir() -> Path:
    """Resolve and ensure the root video frames directory exists."""
    frames_root = Path(settings.VIDEO_FRAMES_DIR).resolve()
    frames_root.mkdir(parents=True, exist_ok=True)
    return frames_root


def get_meeting_frames_dir(meeting_id: int) -> Path:
    """Return the dedicated frames directory for a meeting, guarding against traversal."""
    if meeting_id <= 0:
        raise MediaProcessingError("Invalid meeting ID for frame storage.")
    frames_root = _get_frames_root_dir()
    meeting_dir = (frames_root / f"meeting_{meeting_id}").resolve()
    if meeting_dir.parent != frames_root:
        raise MediaProcessingError("Meeting frames path is outside the allowed directory.")
    return meeting_dir


def resolve_stored_frame_path(image_path: str, meeting_id: int) -> Path:
    """Resolve a stored frame image path and guard against path traversal."""
    if not image_path or "\x00" in image_path:
        raise MediaProcessingError("Invalid frame image path.")

    meeting_dir = get_meeting_frames_dir(meeting_id)
    candidate = Path(image_path)
    resolved = (
        candidate.resolve()
        if candidate.is_absolute()
        else (PROJECT_ROOT / candidate).resolve()
    )

    if resolved.parent != meeting_dir:
        raise MediaProcessingError("Frame image path is outside the meeting frames directory.")

    if resolved.suffix.lower() not in ALLOWED_FRAME_EXTENSIONS:
        raise MediaProcessingError("Unsupported frame image extension.")

    if not resolved.is_file():
        raise MediaProcessingError("Extracted frame image file could not be found on disk.")

    return resolved


def delete_meeting_frames_dir(meeting_id: int) -> None:
    """Safely remove a meeting's extracted frames directory if it exists."""
    try:
        meeting_dir = get_meeting_frames_dir(meeting_id)
    except MediaProcessingError:
        return
    if meeting_dir.exists() and meeting_dir.is_dir():
        shutil.rmtree(meeting_dir, ignore_errors=True)


def _resolve_ffprobe_executable() -> str | None:
    """Resolve the configured FFprobe binary path if available."""
    configured = (settings.FFPROBE_PATH or "ffprobe").strip()
    if not configured:
        configured = "ffprobe"
    return shutil.which(configured)


def _probe_video_duration_seconds(source_path: Path) -> float | None:
    """Probe video duration in seconds using FFprobe, returning None if unavailable."""
    ffprobe_executable = _resolve_ffprobe_executable()
    if ffprobe_executable is None:
        return None

    command = [
        ffprobe_executable,
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(source_path),
    ]
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            shell=False,
            timeout=30,
            check=False,
        )
        if result.returncode == 0 and result.stdout.strip():
            duration = float(result.stdout.strip())
            if duration > 0:
                return duration
    except (OSError, ValueError, subprocess.TimeoutExpired):
        logger.debug("Could not probe duration for '%s'", source_path.name, exc_info=True)
    return None


def extract_video_frames(
    storage_path: str,
    meeting_id: int,
    interval_seconds: float | None = None,
    max_frames: int | None = None,
) -> VideoFrameExtractionResult:
    """Extract representative JPEG frames from a meeting video into a dedicated directory.

    The original uploaded video is preserved. Existing frames for the meeting are
    atomically replaced so repeated runs do not accumulate duplicate files.
    """
    source_path = resolve_stored_media_path(storage_path)
    media_type, _ = ALLOWED_MEDIA_FORMATS[source_path.suffix.lower()]
    if media_type != "video":
        raise MediaProcessingError("Frame extraction is only supported for video files.")

    ffmpeg_executable = _resolve_ffmpeg_executable()

    requested_interval = (
        float(interval_seconds)
        if interval_seconds is not None
        else float(settings.VIDEO_FRAME_INTERVAL_SECONDS)
    )
    if requested_interval <= 0:
        raise MediaProcessingError("Frame sampling interval must be greater than zero.")

    frame_cap = (
        int(max_frames)
        if max_frames is not None
        else int(settings.VIDEO_MAX_FRAMES)
    )
    if frame_cap < 1:
        raise MediaProcessingError("Maximum frame count must be at least 1.")

    duration_seconds = _probe_video_duration_seconds(source_path)
    effective_interval = requested_interval
    if duration_seconds is not None and duration_seconds > 0:
        estimated_frames = duration_seconds / requested_interval
        if estimated_frames > frame_cap:
            effective_interval = duration_seconds / frame_cap

    meeting_dir = get_meeting_frames_dir(meeting_id)

    with tempfile.TemporaryDirectory(prefix=f"meetmind_frames_{meeting_id}_") as temp_dir:
        temp_path = Path(temp_dir)
        output_pattern = temp_path / "frame_%04d.jpg"
        fps_filter = f"fps=1/{effective_interval:.6f}"
        command = [
            ffmpeg_executable,
            "-y",
            "-nostdin",
            "-i",
            str(source_path),
            "-vf",
            fps_filter,
            "-frames:v",
            str(frame_cap),
            "-q:v",
            "2",
            str(output_pattern),
        ]

        logger.info(
            "Starting FFmpeg frame extraction for meeting ID=%d (source='%s', interval=%.2fs, cap=%d)",
            meeting_id,
            source_path.name,
            effective_interval,
            frame_cap,
        )

        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                shell=False,
                timeout=FFMPEG_TIMEOUT_SECONDS,
                check=False,
            )
        except FileNotFoundError as exc:
            raise MediaProcessingError(
                "FFmpeg executable was not found. Install FFmpeg and set FFMPEG_PATH."
            ) from exc
        except subprocess.TimeoutExpired as exc:
            raise MediaProcessingError(
                "Video frame extraction timed out while running FFmpeg."
            ) from exc
        except OSError as exc:
            raise MediaProcessingError(
                "Failed to execute FFmpeg for video frame extraction."
            ) from exc

        if result.returncode != 0:
            stderr_lower = (result.stderr or "").lower()
            logger.error(
                "FFmpeg frame extraction failed for '%s' (exit code %d). Stderr: %s",
                source_path.name,
                result.returncode,
                (result.stderr or "").strip(),
            )
            if "does not contain any stream" in stderr_lower or "no video" in stderr_lower:
                raise MediaProcessingError(
                    "The uploaded file does not contain a valid video stream."
                )
            raise MediaProcessingError(
                "FFmpeg failed to extract frames from the video file. The file may be corrupt or unsupported."
            )

        generated_files = sorted(temp_path.glob("frame_*.jpg"))
        if not generated_files:
            raise MediaProcessingError(
                "No video frames could be extracted from the uploaded file."
            )

        for generated_file in generated_files:
            if not generated_file.is_file() or generated_file.stat().st_size == 0:
                raise MediaProcessingError(
                    f"Extracted frame '{generated_file.name}' is empty or invalid."
                )

        frames_root = meeting_dir.parent
        staging_dir = Path(
            tempfile.mkdtemp(prefix=f".staging_meeting_{meeting_id}_", dir=str(frames_root))
        ).resolve()
        if staging_dir.parent != frames_root:
            shutil.rmtree(staging_dir, ignore_errors=True)
            raise MediaProcessingError("Invalid staging directory for video frames.")

        backup_dir = (
            frames_root / f".backup_meeting_{meeting_id}_{uuid.uuid4().hex[:8]}"
        ).resolve()

        extracted_frames: list[ExtractedFrameInfo] = []
        project_root_resolved = PROJECT_ROOT.resolve()

        try:
            for idx, temp_file in enumerate(generated_files):
                frame_filename = f"frame_{idx + 1:04d}.jpg"
                staged_file = (staging_dir / frame_filename).resolve()
                if staged_file.parent != staging_dir:
                    raise MediaProcessingError("Invalid staged frame destination path.")
                shutil.move(str(temp_file), str(staged_file))

                final_file = (meeting_dir / frame_filename).resolve()
                if final_file.parent != meeting_dir:
                    raise MediaProcessingError("Invalid frame destination path.")

                try:
                    rel_path = final_file.relative_to(project_root_resolved).as_posix()
                except ValueError:
                    rel_path = str(final_file)

                timestamp = round(idx * effective_interval, 2)
                extracted_frames.append(
                    ExtractedFrameInfo(
                        frame_index=idx + 1,
                        timestamp_seconds=timestamp,
                        image_path=rel_path,
                    )
                )

            had_existing = meeting_dir.exists()
            if had_existing:
                meeting_dir.rename(backup_dir)

            try:
                staging_dir.rename(meeting_dir)
            except Exception as exc:
                if had_existing and backup_dir.exists() and not meeting_dir.exists():
                    try:
                        backup_dir.rename(meeting_dir)
                    except OSError:
                        logger.exception(
                            "Failed to restore backup frames directory '%s' to '%s'",
                            backup_dir,
                            meeting_dir,
                        )
                raise MediaProcessingError(
                    "Failed to atomically replace the video frames directory."
                ) from exc
        finally:
            if backup_dir.exists():
                shutil.rmtree(backup_dir, ignore_errors=True)
            if staging_dir.exists():
                shutil.rmtree(staging_dir, ignore_errors=True)

        logger.info(
            "Extracted %d frame(s) for meeting ID=%d into '%s'",
            len(extracted_frames),
            meeting_id,
            meeting_dir,
        )
        return VideoFrameExtractionResult(
            frames=extracted_frames,
            duration_seconds=duration_seconds,
            effective_interval_seconds=effective_interval,
        )
