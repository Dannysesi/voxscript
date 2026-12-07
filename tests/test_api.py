"""Integration tests for VoxScript FastAPI endpoints."""

from pathlib import Path
from types import SimpleNamespace
from typing import Iterator

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings
from app.main import create_app
from app.services import transcription_service as ts_module


class _MockWhisperModel:
    """Mock WhisperModel used in API integration tests."""

    def __init__(self, model_size: str, **_kwargs: object) -> None:
        self.model_size = model_size

    def transcribe(
        self,
        _audio: str,
        *,
        language: str | None = None,
        task: str = "transcribe",
        beam_size: int = 5,
    ) -> tuple[list[SimpleNamespace], SimpleNamespace]:
        segments = [
            SimpleNamespace(start=0.0, end=0.95, text="Hello, welcome to VoxScript.")
        ]
        info = SimpleNamespace(
            language=language or "en",
            language_probability=0.99,
            duration=1.0,
        )
        return segments, info


@pytest.fixture
def api_client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[TestClient, Path]]:
    """Create a FastAPI TestClient backed by isolated SQLite and temp directories."""
    monkeypatch.setattr(ts_module, "WhisperModel", _MockWhisperModel)

    temp_dir = tmp_path / "tmp_audio"
    db_path = tmp_path / "test.db"

    settings = Settings(
        DATABASE_URL=f"sqlite:///{db_path}",
        TEMP_STORAGE_DIR=str(temp_dir),
        PRELOAD_WHISPER_MODEL=False,
        MAX_UPLOAD_SIZE_MB=1,
        RETENTION_DELETE_TEMP_FILES=True,
    )
    app = create_app(settings_override=settings)
    with TestClient(app) as client:
        yield client, temp_dir


def test_health_endpoint(api_client: tuple[TestClient, Path]) -> None:
    client, _ = api_client
    response = client.get(
        "/api/v1/health",
        headers={"Origin": "http://localhost:3000"},
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"
    payload = response.json()
    assert payload["status"] == "healthy"
    assert payload["application"] == "VoxScript"
    assert payload["default_model"] == "base"


def test_upload_transcribe_and_retrieve_flow(
    api_client: tuple[TestClient, Path], sample_wav_file: Path
) -> None:
    client, temp_dir = api_client

    with open(sample_wav_file, "rb") as audio_file:
        response = client.post(
            "/api/v1/transcriptions",
            files={"file": ("../../evil/sample.wav", audio_file, "audio/wav")},
            data={"language": "en", "model_size": "base"},
        )

    assert response.status_code == 200
    data = response.json()
    assert data["id"].startswith("transcription_")
    assert data["status"] == "completed"
    assert data["filename"] == "sample.wav"
    assert data["language"] == "en"
    assert data["duration"] == pytest.approx(1.0, abs=0.05)
    assert data["transcript"] == "Hello, welcome to VoxScript."
    assert data["segments"] == [
        {"start": 0.0, "end": 0.95, "text": "Hello, welcome to VoxScript."}
    ]
    assert data["model_size"] == "base"
    assert data["audio_metadata"]["sample_rate"] == 44100
    assert data["audio_metadata"]["channels"] == 2

    # Temporary files must be cleaned up after processing.
    assert list(temp_dir.iterdir()) == []

    # Retrieve persisted transcription by ID.
    get_resp = client.get(f"/api/v1/transcriptions/{data['id']}")
    assert get_resp.status_code == 200
    assert get_resp.json()["transcript"] == data["transcript"]

    # List transcriptions endpoint returns the created item.
    list_resp = client.get("/api/v1/transcriptions")
    assert list_resp.status_code == 200
    list_data = list_resp.json()
    assert list_data["total"] == 1
    assert list_data["items"][0]["id"] == data["id"]


def test_get_missing_transcription_returns_404(
    api_client: tuple[TestClient, Path],
) -> None:
    client, _ = api_client
    response = client.get("/api/v1/transcriptions/transcription_does_not_exist")
    assert response.status_code == 404
    assert response.json()["error_code"] == "not_found"


def test_invalid_uploads_are_rejected_and_cleaned_up(
    api_client: tuple[TestClient, Path],
) -> None:
    client, temp_dir = api_client

    # Unsupported extension
    resp_ext = client.post(
        "/api/v1/transcriptions",
        files={"file": ("notes.txt", b"plain text", "text/plain")},
    )
    assert resp_ext.status_code == 415
    assert resp_ext.json()["error_code"] == "unsupported_audio_format"

    # Spoofed extension with invalid content
    resp_spoof = client.post(
        "/api/v1/transcriptions",
        files={"file": ("fake.wav", b"not actually wave audio", "audio/wav")},
    )
    assert resp_spoof.status_code == 415
    assert resp_spoof.json()["error_code"] == "unsupported_audio_format"

    # Empty file
    resp_empty = client.post(
        "/api/v1/transcriptions",
        files={"file": ("empty.wav", b"", "audio/wav")},
    )
    assert resp_empty.status_code == 400
    assert resp_empty.json()["error_code"] == "validation_error"

    # Oversized file (> 1 MB configured in fixture)
    oversized_payload = b"RIFF" + (b"\x00" * (1024 * 1024 + 128))
    resp_big = client.post(
        "/api/v1/transcriptions",
        files={"file": ("huge.wav", oversized_payload, "audio/wav")},
    )
    assert resp_big.status_code == 413
    assert resp_big.json()["error_code"] == "file_too_large"

    # Invalid model_size
    resp_model = client.post(
        "/api/v1/transcriptions",
        files={"file": ("test.wav", b"RIFF0000WAVE", "audio/wav")},
        data={"model_size": "nonexistent"},
    )
    assert resp_model.status_code == 400
    assert resp_model.json()["error_code"] == "validation_error"

    assert list(temp_dir.iterdir()) == []
