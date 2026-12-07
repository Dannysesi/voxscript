"""Pydantic schemas for transcription, audio metadata, and health responses."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class TranscriptSegment(BaseModel):
    """Single timestamped segment of recognized speech."""

    start: float = Field(..., ge=0.0, description="Segment start time in seconds.")
    end: float = Field(..., ge=0.0, description="Segment end time in seconds.")
    text: str = Field(..., description="Transcribed text for this segment.")


class AudioMetadata(BaseModel):
    """Technical metadata extracted from the uploaded audio file."""

    duration: Optional[float] = Field(
        default=None, ge=0.0, description="Audio duration in seconds."
    )
    sample_rate: Optional[int] = Field(
        default=None, ge=1, description="Original sample rate in Hz."
    )
    channels: Optional[int] = Field(
        default=None, ge=1, description="Number of audio channels."
    )
    codec: Optional[str] = Field(default=None, description="Detected audio codec.")
    format_name: Optional[str] = Field(
        default=None, description="Detected container format."
    )
    bit_rate: Optional[int] = Field(
        default=None, ge=0, description="Audio bit rate in bits per second."
    )
    file_size_bytes: int = Field(
        ..., ge=0, description="Size of the uploaded file in bytes."
    )


class TranscriptionResponse(BaseModel):
    """Structured transcription result returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: str = Field(..., description="Unique transcription identifier.")
    status: str = Field(..., description="Processing status (e.g., completed).")
    filename: str = Field(..., description="Sanitized original filename.")
    language: Optional[str] = Field(
        default=None, description="Detected or requested ISO language code."
    )
    language_probability: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Model confidence in detected language.",
    )
    duration: Optional[float] = Field(
        default=None, ge=0.0, description="Audio duration in seconds."
    )
    transcript: str = Field(..., description="Full combined transcript text.")
    segments: List[TranscriptSegment] = Field(
        default_factory=list, description="Timestamped transcript segments."
    )
    model_size: str = Field(..., description="Whisper model size used for inference.")
    task: str = Field(default="transcribe", description="ASR task executed.")
    processing_time_seconds: Optional[float] = Field(
        default=None, ge=0.0, description="End-to-end ASR inference time in seconds."
    )
    audio_metadata: Optional[AudioMetadata] = Field(
        default=None, description="Technical metadata of the uploaded audio."
    )
    created_at: datetime = Field(..., description="UTC timestamp of creation.")


class TranscriptionListResponse(BaseModel):
    """Paginated collection of stored transcriptions."""

    items: List[TranscriptionResponse]
    total: int = Field(..., ge=0)


class HealthResponse(BaseModel):
    """Service health-check payload."""

    status: str = "healthy"
    application: str = "VoxScript"
    version: str
    default_model: str
    model_preloaded: bool = False
