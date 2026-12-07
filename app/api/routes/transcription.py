"""Transcription upload and retrieval endpoints."""

import asyncio
import logging
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dependencies import (
    get_app_settings,
    get_audio_service,
    get_db,
    get_metadata_service,
    get_transcription_service,
)
from app.core.config import Settings
from app.core.exceptions import ResourceNotFoundError, TranscriptionError
from app.models.transcription import TranscriptionRecord
from app.schemas.transcription import TranscriptionListResponse, TranscriptionResponse
from app.services.audio_service import AudioService
from app.services.metadata_service import MetadataService
from app.services.transcription_service import TranscriptionService
from app.utils.file_handler import (
    cleanup_job_dir,
    create_isolated_job_dir,
    generate_job_id,
    save_async_upload,
)
from app.utils.validators import (
    sanitize_filename,
    validate_audio_content,
    validate_file_extension,
    validate_language,
    validate_model_size,
    validate_task,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/transcriptions", tags=["Transcriptions"])


@router.post("", response_model=TranscriptionResponse)
async def create_transcription(
    file: UploadFile = File(..., description="Audio file to transcribe."),
    language: Optional[str] = Form(
        default=None, description="Optional ISO language code (e.g., en)."
    ),
    model_size: Optional[str] = Form(
        default=None, description="Whisper model size (tiny, base, small, medium, large-v3)."
    ),
    task: Optional[str] = Form(
        default="transcribe", description="ASR task (currently: transcribe)."
    ),
    settings: Settings = Depends(get_app_settings),
    db: Session = Depends(get_db),
    audio_service: AudioService = Depends(get_audio_service),
    metadata_service: MetadataService = Depends(get_metadata_service),
    transcription_service: TranscriptionService = Depends(get_transcription_service),
) -> TranscriptionResponse:
    """Upload, validate, preprocess, and transcribe an audio recording."""
    resolved_model = validate_model_size(model_size, settings.WHISPER_MODEL_SIZE)
    resolved_task = validate_task(task)
    resolved_language = validate_language(language)

    display_filename = sanitize_filename(file.filename)
    extension = validate_file_extension(display_filename)

    job_id = generate_job_id()
    job_dir = create_isolated_job_dir(settings.temp_storage_path, job_id)
    raw_audio_path = job_dir / f"source{extension}"
    preprocessed_path = job_dir / "preprocessed.wav"

    try:
        await save_async_upload(
            file,
            raw_audio_path,
            max_bytes=settings.max_upload_size_bytes,
        )

        await run_in_threadpool(validate_audio_content, raw_audio_path)
        audio_metadata = await run_in_threadpool(
            metadata_service.extract_metadata, raw_audio_path
        )

        await run_in_threadpool(
            audio_service.preprocess_audio, raw_audio_path, preprocessed_path
        )

        try:
            result = await asyncio.wait_for(
                run_in_threadpool(
                    transcription_service.transcribe,
                    preprocessed_path,
                    language=resolved_language,
                    model_size=resolved_model,
                    task=resolved_task,
                ),
                timeout=settings.REQUEST_TIMEOUT_SECONDS,
            )
        except asyncio.TimeoutError as exc:
            raise TranscriptionError(
                f"Transcription timed out after {settings.REQUEST_TIMEOUT_SECONDS} seconds.",
                status_code=504,
                error_code="transcription_timeout",
            ) from exc

        duration = (
            audio_metadata.duration
            if audio_metadata.duration is not None
            else result.duration
        )

        record = TranscriptionRecord(
            id=job_id,
            status="completed",
            filename=display_filename,
            language=result.language,
            language_probability=result.language_probability,
            duration=duration,
            transcript=result.transcript,
            segments_json=[seg.model_dump() for seg in result.segments],
            audio_metadata_json=audio_metadata.model_dump(),
            model_size=result.model_size,
            task=result.task,
            processing_time_seconds=result.processing_time_seconds,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record.to_schema()
    finally:
        await file.close()
        if settings.RETENTION_DELETE_TEMP_FILES:
            cleanup_job_dir(job_dir)


@router.get("", response_model=TranscriptionListResponse)
def list_transcriptions(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> TranscriptionListResponse:
    """List stored transcriptions ordered by newest first."""
    total = db.scalar(select(func.count()).select_from(TranscriptionRecord)) or 0
    rows = db.scalars(
        select(TranscriptionRecord)
        .order_by(TranscriptionRecord.created_at.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return TranscriptionListResponse(
        items=[row.to_schema() for row in rows],
        total=int(total),
    )


@router.get("/{transcription_id}", response_model=TranscriptionResponse)
def get_transcription(
    transcription_id: str,
    db: Session = Depends(get_db),
) -> TranscriptionResponse:
    """Retrieve a previously stored transcription by ID."""
    record = db.get(TranscriptionRecord, transcription_id)
    if record is None:
        raise ResourceNotFoundError(
            f"Transcription '{transcription_id}' was not found.",
            details={"transcription_id": transcription_id},
        )
    return record.to_schema()
