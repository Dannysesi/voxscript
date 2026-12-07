"""Audio preprocessing service backed by FFmpeg."""

import logging
import shutil
import subprocess
from pathlib import Path
from typing import Optional

from app.core.exceptions import AudioProcessingError

logger = logging.getLogger(__name__)


class AudioService:
    """Converts and normalizes uploaded audio into Whisper-ready 16 kHz mono PCM WAV."""

    def __init__(
        self,
        ffmpeg_path: Optional[str] = None,
        target_sample_rate: int = 16000,
        target_channels: int = 1,
        timeout_seconds: int = 120,
    ) -> None:
        self.ffmpeg_path = ffmpeg_path
        self.target_sample_rate = target_sample_rate
        self.target_channels = target_channels
        self.timeout_seconds = timeout_seconds

    def resolve_ffmpeg_executable(self) -> str:
        """Locate the FFmpeg binary via config, system PATH, or imageio-ffmpeg."""
        if self.ffmpeg_path:
            configured = Path(self.ffmpeg_path)
            if configured.is_file():
                return str(configured)
            found = shutil.which(self.ffmpeg_path)
            if found:
                return found
            raise AudioProcessingError(
                f"Configured FFmpeg binary not found: {self.ffmpeg_path}"
            )

        system_ffmpeg = shutil.which("ffmpeg")
        if system_ffmpeg:
            return system_ffmpeg

        try:
            import imageio_ffmpeg

            return imageio_ffmpeg.get_ffmpeg_exe()
        except Exception as exc:
            raise AudioProcessingError(
                "FFmpeg binary not found on PATH and imageio-ffmpeg is unavailable."
            ) from exc

    def preprocess_audio(self, input_path: Path, output_path: Path) -> Path:
        """Convert `input_path` to 16 kHz mono 16-bit PCM WAV at `output_path`."""
        if not input_path.exists():
            raise AudioProcessingError(f"Input audio file does not exist: {input_path}")

        ffmpeg_exe = self.resolve_ffmpeg_executable()
        output_path.parent.mkdir(parents=True, exist_ok=True)

        command = [
            ffmpeg_exe,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(input_path),
            "-vn",
            "-acodec",
            "pcm_s16le",
            "-ar",
            str(self.target_sample_rate),
            "-ac",
            str(self.target_channels),
            str(output_path),
        ]

        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=self.timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise AudioProcessingError(
                f"Audio preprocessing timed out after {self.timeout_seconds} seconds."
            ) from exc
        except OSError as exc:
            raise AudioProcessingError(f"Failed to execute FFmpeg: {exc}") from exc

        if result.returncode != 0:
            stderr_msg = (result.stderr or "").strip() or "Unknown FFmpeg error."
            logger.error("FFmpeg failed (code %s): %s", result.returncode, stderr_msg)
            raise AudioProcessingError(f"FFmpeg preprocessing failed: {stderr_msg}")

        if not output_path.exists() or output_path.stat().st_size <= 44:
            raise AudioProcessingError(
                "Preprocessed audio output is empty or missing."
            )

        return output_path
