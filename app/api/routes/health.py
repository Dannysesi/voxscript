"""Health check endpoint."""

from fastapi import APIRouter, Depends

from app.api.dependencies import get_app_settings, get_transcription_service
from app.core.config import Settings
from app.schemas.transcription import HealthResponse
from app.services.transcription_service import TranscriptionService

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse)
def health_check(
    settings: Settings = Depends(get_app_settings),
    transcription_service: TranscriptionService = Depends(get_transcription_service),
) -> HealthResponse:
    """Return service health status and model readiness."""
    return HealthResponse(
        status="healthy",
        application=settings.APP_NAME,
        version=settings.APP_VERSION,
        default_model=settings.WHISPER_MODEL_SIZE,
        model_preloaded=transcription_service.is_model_loaded(),
    )
