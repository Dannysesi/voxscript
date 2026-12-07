"""Framework-agnostic speech recognition service powered by faster-whisper."""

import io
import logging
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional
import wave

import av
from faster_whisper import WhisperModel
import numpy as np

from app.core.exceptions import TranscriptionError
from app.schemas.transcription import TranscriptSegment
from app.utils.validators import validate_language, validate_model_size, validate_task

logger = logging.getLogger(__name__)


def _load_audio_array(audio_path: Path, sampling_rate: int = 16000) -> np.ndarray:
    """Decode an audio file into a mono float32 NumPy waveform at `sampling_rate` Hz.

    Reading preprocessed 16 kHz mono 16-bit PCM WAV directly (with PyAV fallback
    for arbitrary containers) avoids faster-whisper's `metadata_errors` kwarg
    incompatibility with newer PyAV releases.
    """
    if audio_path.suffix.lower() == ".wav":
        try:
            with wave.open(str(audio_path), "rb") as wav_file:
                if (
                    wav_file.getnchannels() == 1
                    and wav_file.getsampwidth() == 2
                    and wav_file.getframerate() == sampling_rate
                ):
                    raw_frames = wav_file.readframes(wav_file.getnframes())
                    return np.frombuffer(raw_frames, dtype=np.int16).astype(np.float32) / 32768.0
        except wave.Error:
            pass

    resampler = av.audio.resampler.AudioResampler(
        format="s16",
        layout="mono",
        rate=sampling_rate,
    )
    raw_buffer = io.BytesIO()
    with av.open(str(audio_path), mode="r") as container:
        for frame in container.decode(audio=0):
            for resampled in resampler.resample(frame):
                raw_buffer.write(resampled.to_ndarray().tobytes())
        for resampled in resampler.resample(None):
            raw_buffer.write(resampled.to_ndarray().tobytes())

    pcm_bytes = raw_buffer.getvalue()
    if not pcm_bytes:
        return np.zeros(0, dtype=np.float32)
    return np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float32) / 32768.0


@dataclass(frozen=True)
class TranscriptionResult:
    """Output produced by TranscriptionService without HTTP coupling."""

    transcript: str
    segments: List[TranscriptSegment]
    language: Optional[str]
    language_probability: Optional[float]
    duration: Optional[float]
    model_size: str
    task: str
    processing_time_seconds: float


class TranscriptionService:
    """Thread-safe wrapper around faster-whisper with cached model loading."""

    def __init__(
        self,
        default_model_size: str = "base",
        device: str = "cpu",
        compute_type: str = "int8",
        beam_size: int = 5,
        download_root: Optional[str] = None,
    ) -> None:
        self.default_model_size = validate_model_size(default_model_size, "base")
        self.device = device
        self.compute_type = compute_type
        self.beam_size = beam_size
        self.download_root = download_root
        self._models: Dict[str, WhisperModel] = {}
        self._lock = threading.Lock()

    def is_model_loaded(self, model_size: Optional[str] = None) -> bool:
        """Return True if the requested (or default) model is currently cached."""
        target_model = validate_model_size(model_size, self.default_model_size)
        return target_model in self._models

    def get_model(self, model_size: Optional[str] = None) -> WhisperModel:
        """Load or retrieve a cached WhisperModel instance for `model_size`."""
        target_model = validate_model_size(model_size, self.default_model_size)

        if target_model in self._models:
            return self._models[target_model]

        with self._lock:
            if target_model in self._models:
                return self._models[target_model]

            logger.info(
                "Loading faster-whisper model '%s' (device=%s, compute_type=%s)",
                target_model,
                self.device,
                self.compute_type,
            )
            try:
                model = WhisperModel(
                    target_model,
                    device=self.device,
                    compute_type=self.compute_type,
                    download_root=self.download_root,
                )
            except Exception as exc:
                logger.exception("Failed to load Whisper model '%s'", target_model)
                raise TranscriptionError(
                    f"Failed to load Whisper model '{target_model}': {exc}"
                ) from exc

            self._models[target_model] = model
            return model

    def preload_default_model(self) -> None:
        """Preload the configured default Whisper model into memory."""
        self.get_model(self.default_model_size)

    def transcribe(
        self,
        audio_path: Path,
        *,
        language: Optional[str] = None,
        model_size: Optional[str] = None,
        task: Optional[str] = "transcribe",
    ) -> TranscriptionResult:
        """Run ASR inference on a preprocessed audio file."""
        if not audio_path.exists():
            raise TranscriptionError(f"Audio file for transcription not found: {audio_path}")

        resolved_model = validate_model_size(model_size, self.default_model_size)
        resolved_task = validate_task(task)
        resolved_language = validate_language(language)

        model = self.get_model(resolved_model)
        started_at = time.perf_counter()

        try:
            audio_input = _load_audio_array(audio_path)
            raw_segments, info = model.transcribe(
                audio_input,
                language=resolved_language,
                task=resolved_task,
                beam_size=self.beam_size,
            )

            segments: List[TranscriptSegment] = []
            for seg in raw_segments:
                text = (seg.text or "").strip()
                if not text:
                    continue
                segments.append(
                    TranscriptSegment(
                        start=round(max(0.0, float(seg.start)), 3),
                        end=round(max(0.0, float(seg.end)), 3),
                        text=text,
                    )
                )

            full_transcript = " ".join(seg.text for seg in segments).strip()
            elapsed = round(time.perf_counter() - started_at, 3)

            detected_language = getattr(info, "language", None) or resolved_language
            lang_prob_raw = getattr(info, "language_probability", None)
            lang_prob = (
                round(float(lang_prob_raw), 4) if lang_prob_raw is not None else None
            )
            duration_raw = getattr(info, "duration", None)
            duration = (
                round(float(duration_raw), 3) if duration_raw is not None else None
            )

            return TranscriptionResult(
                transcript=full_transcript,
                segments=segments,
                language=detected_language,
                language_probability=lang_prob,
                duration=duration,
                model_size=resolved_model,
                task=resolved_task,
                processing_time_seconds=elapsed,
            )
        except TranscriptionError:
            raise
        except Exception as exc:
            logger.exception("ASR inference failed for %s", audio_path)
            raise TranscriptionError(f"Speech recognition failed: {exc}") from exc
