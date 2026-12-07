"""Unit tests for audio validation, file handling, metadata, and FFmpeg preprocessing."""

import io
from pathlib import Path
import wave

import pytest

from app.core.exceptions import (
    AudioProcessingError,
    FileTooLargeError,
    MetadataExtractionError,
    UnsupportedAudioFormatError,
    ValidationError,
)
from app.services.audio_service import AudioService
from app.services.metadata_service import MetadataService
from app.utils.file_handler import (
    cleanup_job_dir,
    create_isolated_job_dir,
    save_upload_stream,
)
from app.utils.validators import (
    sanitize_filename,
    validate_audio_content,
    validate_file_extension,
    validate_magic_bytes,
)


def test_sanitize_filename_prevents_traversal_and_control_chars() -> None:
    assert sanitize_filename("../../etc/passwd") == "passwd"
    assert sanitize_filename(r"C:\Users\alice\recording.wav") == "recording.wav"
    assert sanitize_filename("hello\x00world.mp3") == "helloworld.mp3"
    assert sanitize_filename("..") == "audio"
    assert sanitize_filename(None) == "audio"


def test_validate_file_extension() -> None:
    assert validate_file_extension("voice.WAV") == ".wav"
    assert validate_file_extension("track.mp3") == ".mp3"
    assert validate_file_extension("memo.m4a") == ".m4a"
    assert validate_file_extension("studio.flac") == ".flac"
    assert validate_file_extension("podcast.ogg") == ".ogg"

    with pytest.raises(UnsupportedAudioFormatError):
        validate_file_extension("notes.txt")

    with pytest.raises(UnsupportedAudioFormatError):
        validate_file_extension("no_extension")


def test_validate_magic_bytes_rejects_spoofed_content() -> None:
    with pytest.raises(UnsupportedAudioFormatError):
        validate_magic_bytes(b"Not an audio file at all", ".wav")

    with pytest.raises(UnsupportedAudioFormatError):
        validate_magic_bytes(b"abc", ".mp3")

    validate_magic_bytes(b"RIFF\x00\x00\x00\x00WAVEfmt ", ".wav")
    validate_magic_bytes(b"fLaC\x00\x00\x00\x22", ".flac")
    validate_magic_bytes(b"OggS\x00\x02", ".ogg")
    validate_magic_bytes(b"\x00\x00\x00\x20ftypM4A ", ".m4a")
    validate_magic_bytes(b"ID3\x04\x00\x00", ".mp3")


def test_validate_audio_content_valid_and_spoofed(
    sample_wav_file: Path, tmp_path: Path
) -> None:
    validate_audio_content(sample_wav_file)

    spoofed = tmp_path / "spoofed.wav"
    spoofed.write_bytes(b"RIFF\x00\x00\x00\x00WAVE_corrupted_payload")
    with pytest.raises(UnsupportedAudioFormatError):
        validate_audio_content(spoofed)


def test_save_upload_stream_enforces_size_and_non_empty(tmp_path: Path) -> None:
    dest = tmp_path / "out.wav"
    bytes_written = save_upload_stream(io.BytesIO(b"12345"), dest, max_bytes=10)
    assert bytes_written == 5
    assert dest.read_bytes() == b"12345"

    oversized_dest = tmp_path / "too_big.wav"
    with pytest.raises(FileTooLargeError):
        save_upload_stream(io.BytesIO(b"0" * 25), oversized_dest, max_bytes=10)
    assert not oversized_dest.exists()

    empty_dest = tmp_path / "empty.wav"
    with pytest.raises(ValidationError):
        save_upload_stream(io.BytesIO(b""), empty_dest, max_bytes=10)
    assert not empty_dest.exists()


def test_isolated_job_dir_and_cleanup(tmp_path: Path) -> None:
    job_dir = create_isolated_job_dir(tmp_path, "transcription_abc123")
    assert job_dir.exists()
    (job_dir / "temp.wav").write_bytes(b"data")

    cleanup_job_dir(job_dir)
    assert not job_dir.exists()

    with pytest.raises(ValidationError):
        create_isolated_job_dir(tmp_path, "../escape")


def test_metadata_service_extracts_audio_properties(
    sample_wav_file: Path, tmp_path: Path
) -> None:
    service = MetadataService()
    metadata = service.extract_metadata(sample_wav_file)

    assert metadata.sample_rate == 44100
    assert metadata.channels == 2
    assert metadata.duration == pytest.approx(1.0, abs=0.05)
    assert metadata.codec == "pcm_s16le"
    assert metadata.file_size_bytes == sample_wav_file.stat().st_size

    with pytest.raises(MetadataExtractionError):
        service.extract_metadata(tmp_path / "missing.wav")


def test_audio_service_preprocesses_to_16khz_mono(
    sample_wav_file: Path, tmp_path: Path
) -> None:
    service = AudioService(target_sample_rate=16000, target_channels=1)
    preprocessed = tmp_path / "preprocessed.wav"

    result_path = service.preprocess_audio(sample_wav_file, preprocessed)
    assert result_path == preprocessed
    assert preprocessed.exists()

    with wave.open(str(preprocessed), "rb") as wav_file:
        assert wav_file.getframerate() == 16000
        assert wav_file.getnchannels() == 1
        assert wav_file.getsampwidth() == 2

    with pytest.raises(AudioProcessingError):
        service.preprocess_audio(tmp_path / "missing.wav", tmp_path / "fail.wav")
