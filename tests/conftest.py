"""Shared pytest helpers and fixtures for generating test audio files."""

import math
from pathlib import Path
import struct
import wave

import pytest


def write_sine_wav(
    path: Path,
    *,
    duration_seconds: float = 1.0,
    sample_rate: int = 44100,
    channels: int = 2,
    frequency_hz: float = 440.0,
) -> Path:
    """Create a valid PCM WAV file containing a sine wave for testing."""
    num_frames = int(duration_seconds * sample_rate)
    amplitude = 12000

    with wave.open(str(path), "wb") as wav_file:
        wav_file.setnchannels(channels)
        wav_file.setsampwidth(2)  # 16-bit PCM
        wav_file.setframerate(sample_rate)

        frames = bytearray()
        for i in range(num_frames):
            sample = int(
                amplitude * math.sin(2.0 * math.pi * frequency_hz * i / sample_rate)
            )
            packed = struct.pack("<h", sample)
            frames.extend(packed * channels)

        wav_file.writeframes(bytes(frames))

    return path


@pytest.fixture
def sample_wav_file(tmp_path: Path) -> Path:
    """Generate a 1-second stereo 44.1 kHz WAV file."""
    return write_sine_wav(tmp_path / "sample.wav")
