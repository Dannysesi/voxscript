"""Audio metadata extraction service using PyAV."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import av

from app.core.exceptions import MetadataExtractionError
from app.schemas.transcription import AudioMetadata

logger = logging.getLogger(__name__)


class MetadataService:
    """Extracts technical audio metadata from validated media files."""

    def extract_metadata(self, file_path: Path) -> AudioMetadata:
        """Inspect `file_path` and return structured AudioMetadata."""
        if not file_path.exists():
            raise MetadataExtractionError(f"Audio file not found: {file_path}")

        file_size = file_path.stat().st_size

        try:
            with av.open(str(file_path)) as container:
                if not container.streams.audio:
                    raise MetadataExtractionError(
                        "File contains no audio stream for metadata extraction."
                    )

                audio_stream = container.streams.audio[0]
                duration = self._extract_duration(container, audio_stream)
                bit_rate = container.bit_rate or audio_stream.bit_rate

                return AudioMetadata(
                    duration=round(duration, 3) if duration is not None else None,
                    sample_rate=audio_stream.sample_rate,
                    channels=audio_stream.channels,
                    codec=audio_stream.codec_context.name
                    if audio_stream.codec_context
                    else None,
                    format_name=container.format.name if container.format else None,
                    bit_rate=int(bit_rate) if bit_rate else None,
                    file_size_bytes=file_size,
                )
        except MetadataExtractionError:
            raise
        except Exception as exc:
            logger.exception("Failed to extract metadata from %s", file_path)
            raise MetadataExtractionError(
                f"Failed to extract audio metadata: {exc}"
            ) from exc

    @staticmethod
    def _extract_duration(container: av.container.InputContainer, audio_stream: av.audio.stream.AudioStream) -> Optional[float]:
        """Compute duration in seconds from container or stream timestamps."""
        if container.duration is not None and container.duration > 0:
            return float(container.duration / av.time_base)
        if audio_stream.duration is not None and audio_stream.time_base is not None:
            return float(audio_stream.duration * audio_stream.time_base)
        return None
