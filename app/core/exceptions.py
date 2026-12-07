"""Domain-specific exceptions for VoxScript.

These exceptions are framework-agnostic so services and utilities remain
decoupled from FastAPI HTTP primitives.
"""

from typing import Any, Optional


class VoxScriptError(Exception):
    """Base exception for all VoxScript domain errors."""

    status_code: int = 500
    error_code: str = "internal_error"

    def __init__(
        self,
        message: str,
        *,
        status_code: Optional[int] = None,
        error_code: Optional[str] = None,
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        if error_code is not None:
            self.error_code = error_code
        self.details = details or {}


class ValidationError(VoxScriptError):
    """Raised when user-supplied parameters or files fail validation."""

    status_code = 400
    error_code = "validation_error"


class UnsupportedAudioFormatError(ValidationError):
    """Raised when an uploaded file has an unsupported format or invalid content."""

    status_code = 415
    error_code = "unsupported_audio_format"


class FileTooLargeError(ValidationError):
    """Raised when an uploaded file exceeds the configured size limit."""

    status_code = 413
    error_code = "file_too_large"


class MetadataExtractionError(VoxScriptError):
    """Raised when audio metadata cannot be extracted."""

    status_code = 422
    error_code = "metadata_extraction_error"


class AudioProcessingError(VoxScriptError):
    """Raised when FFmpeg preprocessing fails."""

    status_code = 422
    error_code = "audio_processing_error"


class TranscriptionError(VoxScriptError):
    """Raised when ASR model loading or inference fails."""

    status_code = 500
    error_code = "transcription_error"


class ResourceNotFoundError(VoxScriptError):
    """Raised when a requested transcription record does not exist."""

    status_code = 404
    error_code = "not_found"
