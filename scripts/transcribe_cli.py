#!/usr/bin/env python3
"""Standalone CLI script for running VoxScript audio preprocessing and ASR locally."""

import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

# Ensure repository root is importable when invoked as `python scripts/transcribe_cli.py`.
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.core.config import get_settings
from app.services.audio_service import AudioService
from app.services.metadata_service import MetadataService
from app.services.transcription_service import TranscriptionService
from app.utils.validators import validate_audio_content, validate_file_extension


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Transcribe an audio file using VoxScript services."
    )
    parser.add_argument("audio_path", type=Path, help="Path to input audio file.")
    parser.add_argument("--language", type=str, default=None, help="ISO language code.")
    parser.add_argument(
        "--model-size",
        type=str,
        default=None,
        help="Whisper model size (tiny, base, small, medium, large-v3).",
    )
    args = parser.parse_args()

    input_path = args.audio_path.resolve()
    validate_file_extension(input_path.name)
    validate_audio_content(input_path)

    settings = get_settings()
    metadata_service = MetadataService()
    audio_service = AudioService(
        ffmpeg_path=settings.FFMPEG_PATH,
        target_sample_rate=settings.TARGET_SAMPLE_RATE,
        target_channels=settings.TARGET_CHANNELS,
    )
    transcription_service = TranscriptionService(
        default_model_size=settings.WHISPER_MODEL_SIZE,
        device=settings.WHISPER_DEVICE,
        compute_type=settings.WHISPER_COMPUTE_TYPE,
        beam_size=settings.WHISPER_BEAM_SIZE,
        download_root=settings.WHISPER_DOWNLOAD_ROOT,
    )

    metadata = metadata_service.extract_metadata(input_path)

    with TemporaryDirectory() as tmp_dir:
        preprocessed_path = Path(tmp_dir) / "preprocessed.wav"
        audio_service.preprocess_audio(input_path, preprocessed_path)
        result = transcription_service.transcribe(
            preprocessed_path,
            language=args.language,
            model_size=args.model_size,
        )

    output = {
        "filename": input_path.name,
        "language": result.language,
        "language_probability": result.language_probability,
        "duration": metadata.duration or result.duration,
        "model_size": result.model_size,
        "processing_time_seconds": result.processing_time_seconds,
        "transcript": result.transcript,
        "segments": [seg.model_dump() for seg in result.segments],
        "audio_metadata": metadata.model_dump(),
    }
    print(json.dumps(output, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
