"""Input, filename, parameter, and audio content validation utilities."""

import re
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Optional

import av

from app.core.config import (
    SUPPORTED_AUDIO_EXTENSIONS,
    SUPPORTED_TASKS,
    SUPPORTED_WHISPER_MODELS,
)
from app.core.exceptions import UnsupportedAudioFormatError, ValidationError

_LANGUAGE_PATTERN = re.compile(r"^[a-zA-Z]{2,3}(?:-[a-zA-Z0-9]{2,8})?$")
_CONTROL_CHARS_PATTERN = re.compile(r"[\x00-\x1f\x7f]")


def sanitize_filename(filename: Optional[str]) -> str:
    """Return a safe display filename stripped of directory components and control chars."""
    if not filename:
        return "audio"

    # Strip both POSIX and Windows path separators to neutralize traversal attempts.
    posix_name = PurePosixPath(filename).name
    clean_name = PureWindowsPath(posix_name).name
    clean_name = _CONTROL_CHARS_PATTERN.sub("", clean_name).strip()

    if not clean_name or clean_name in {".", ".."}:
        return "audio"

    return clean_name[:255]


def validate_file_extension(filename: str) -> str:
    """Validate and return the lowercase audio file extension."""
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_AUDIO_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_AUDIO_EXTENSIONS))
        raise UnsupportedAudioFormatError(
            f"Unsupported audio extension '{ext or 'none'}'. Supported formats: {supported}.",
            details={"extension": ext, "supported": sorted(SUPPORTED_AUDIO_EXTENSIONS)},
        )
    return ext


def _has_mp3_sync(header: bytes) -> bool:
    """Check whether buffer begins with ID3 tag or contains an MPEG audio frame sync."""
    if header.startswith(b"ID3"):
        return True
    for i in range(len(header) - 1):
        if header[i] == 0xFF and (header[i + 1] & 0xE0) == 0xE0:
            # Verify layer != 00 and bitrate index != 1111 to avoid false positives.
            layer = (header[i + 1] >> 1) & 0x03
            if layer != 0:
                return True
    return False


def validate_magic_bytes(header: bytes, extension: str) -> None:
    """Verify that the file header bytes match the claimed audio container format."""
    if len(header) < 4:
        raise UnsupportedAudioFormatError(
            "Uploaded file is too small to be a valid audio file."
        )

    ext = extension.lower()
    valid = False

    if ext == ".wav":
        valid = len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WAVE"
    elif ext == ".flac":
        valid = header[:4] == b"fLaC"
    elif ext == ".ogg":
        valid = header[:4] == b"OggS"
    elif ext == ".m4a":
        valid = len(header) >= 12 and header[4:8] == b"ftyp"
    elif ext == ".mp3":
        valid = _has_mp3_sync(header[:4096])

    if not valid:
        raise UnsupportedAudioFormatError(
            f"File contents do not match expected '{ext}' audio signature.",
            details={"extension": ext},
        )


def validate_audio_content(file_path: Path) -> None:
    """Probe the file with PyAV to confirm it contains a decodable audio stream."""
    try:
        with open(file_path, "rb") as f:
            header = f.read(4096)
        validate_magic_bytes(header, file_path.suffix.lower())

        with av.open(str(file_path)) as container:
            if not container.streams.audio:
                raise UnsupportedAudioFormatError(
                    "Uploaded file contains no audio streams."
                )
    except UnsupportedAudioFormatError:
        raise
    except Exception as exc:
        raise UnsupportedAudioFormatError(
            f"Uploaded file is not a valid or readable audio file: {exc}"
        ) from exc


def validate_model_size(model_size: Optional[str], default: str) -> str:
    """Validate requested Whisper model size."""
    if model_size is None or not model_size.strip():
        return default
    normalized = model_size.strip().lower()
    if normalized not in SUPPORTED_WHISPER_MODELS:
        raise ValidationError(
            f"Unsupported model_size '{model_size}'. Allowed: {sorted(SUPPORTED_WHISPER_MODELS)}.",
            details={
                "model_size": model_size,
                "supported": sorted(SUPPORTED_WHISPER_MODELS),
            },
        )
    return normalized


def validate_task(task: Optional[str]) -> str:
    """Validate requested ASR task."""
    if task is None or not task.strip():
        return "transcribe"
    normalized = task.strip().lower()
    if normalized not in SUPPORTED_TASKS:
        raise ValidationError(
            f"Unsupported task '{task}'. Supported tasks: {sorted(SUPPORTED_TASKS)}.",
            details={"task": task, "supported": sorted(SUPPORTED_TASKS)},
        )
    return normalized


def validate_language(language: Optional[str]) -> Optional[str]:
    """Validate optional ISO language code."""
    if language is None or not language.strip():
        return None
    normalized = language.strip().lower()
    if not _LANGUAGE_PATTERN.match(normalized):
        raise ValidationError(
            f"Invalid language code '{language}'. Expected an ISO language code such as 'en' or 'fr'.",
            details={"language": language},
        )
    return normalized
