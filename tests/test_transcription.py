"""Unit tests for TranscriptionService and parameter validation."""

from pathlib import Path
from types import SimpleNamespace
from typing import Any, List

import pytest

from app.core.exceptions import TranscriptionError, ValidationError
from app.services import transcription_service as ts_module
from app.services.transcription_service import TranscriptionService
from app.utils.validators import (
    validate_language,
    validate_model_size,
    validate_task,
)


class _FakeWhisperModel:
    """Deterministic stand-in for faster_whisper.WhisperModel."""

    init_calls: List[dict[str, Any]] = []

    def __init__(
        self,
        model_size_or_path: str,
        *,
        device: str = "cpu",
        compute_type: str = "int8",
        download_root: str | None = None,
    ) -> None:
        self.__class__.init_calls.append(
            {
                "model_size": model_size_or_path,
                "device": device,
                "compute_type": compute_type,
                "download_root": download_root,
            }
        )

    def transcribe(
        self,
        audio: str,
        *,
        language: str | None = None,
        task: str = "transcribe",
        beam_size: int = 5,
    ) -> tuple[list[SimpleNamespace], SimpleNamespace]:
        segments = [
            SimpleNamespace(start=0.0, end=1.42, text=" Hello, welcome to VoxScript. "),
            SimpleNamespace(start=1.42, end=2.0, text="   "),
            SimpleNamespace(start=2.0, end=3.15, text=" Testing audio intelligence. "),
        ]
        info = SimpleNamespace(
            language=language or "en",
            language_probability=0.9876,
            duration=3.15,
        )
        return segments, info


def test_parameter_validators() -> None:
    assert validate_model_size(None, "base") == "base"
    assert validate_model_size("SMALL", "base") == "small"
    with pytest.raises(ValidationError):
        validate_model_size("gpt-4o", "base")

    assert validate_task(None) == "transcribe"
    assert validate_task("Transcribe") == "transcribe"
    with pytest.raises(ValidationError):
        validate_task("translate")

    assert validate_language(None) is None
    assert validate_language("  EN ") == "en"
    with pytest.raises(ValidationError):
        validate_language("english-invalid-12345")


def test_transcription_service_caches_models_and_formats_segments(
    monkeypatch: pytest.MonkeyPatch, sample_wav_file: Path
) -> None:
    _FakeWhisperModel.init_calls = []
    monkeypatch.setattr(ts_module, "WhisperModel", _FakeWhisperModel)

    service = TranscriptionService(default_model_size="base")
    assert not service.is_model_loaded("base")

    first = service.transcribe(sample_wav_file)
    assert service.is_model_loaded("base")
    second = service.transcribe(sample_wav_file, language="fr")

    # Model should only be instantiated once for repeated calls to 'base'.
    assert len(_FakeWhisperModel.init_calls) == 1
    assert first.transcript == "Hello, welcome to VoxScript. Testing audio intelligence."
    assert len(first.segments) == 2
    assert first.segments[0].start == 0.0
    assert first.segments[0].end == 1.42
    assert first.language == "en"
    assert first.language_probability == 0.9876
    assert first.duration == 3.15
    assert first.model_size == "base"
    assert first.task == "transcribe"
    assert second.language == "fr"


def test_transcription_service_missing_file_raises(tmp_path: Path) -> None:
    service = TranscriptionService(default_model_size="base")
    with pytest.raises(TranscriptionError):
        service.transcribe(tmp_path / "does_not_exist.wav")
