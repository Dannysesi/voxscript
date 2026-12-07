"""FastAPI application factory and entrypoint for VoxScript."""

from contextlib import asynccontextmanager
import logging
from typing import AsyncIterator, Optional

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes.health import router as health_router
from app.api.routes.transcription import router as transcription_router
from app.core.config import Settings, get_settings
from app.core.exceptions import VoxScriptError
from app.models.transcription import create_db_engine, create_session_factory, init_db
from app.services.audio_service import AudioService
from app.services.metadata_service import MetadataService
from app.services.transcription_service import TranscriptionService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


def create_app(settings_override: Optional[Settings] = None) -> FastAPI:
    """Construct and configure the VoxScript FastAPI application."""
    settings = settings_override or get_settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        settings.temp_storage_path.mkdir(parents=True, exist_ok=True)

        engine = create_db_engine(settings.DATABASE_URL)
        init_db(engine)
        session_factory = create_session_factory(engine)

        audio_service = AudioService(
            ffmpeg_path=settings.FFMPEG_PATH,
            target_sample_rate=settings.TARGET_SAMPLE_RATE,
            target_channels=settings.TARGET_CHANNELS,
            timeout_seconds=settings.REQUEST_TIMEOUT_SECONDS,
        )
        metadata_service = MetadataService()
        transcription_service = TranscriptionService(
            default_model_size=settings.WHISPER_MODEL_SIZE,
            device=settings.WHISPER_DEVICE,
            compute_type=settings.WHISPER_COMPUTE_TYPE,
            beam_size=settings.WHISPER_BEAM_SIZE,
            download_root=settings.WHISPER_DOWNLOAD_ROOT,
        )

        application.state.settings = settings
        application.state.engine = engine
        application.state.session_factory = session_factory
        application.state.audio_service = audio_service
        application.state.metadata_service = metadata_service
        application.state.transcription_service = transcription_service

        if settings.PRELOAD_WHISPER_MODEL:
            try:
                transcription_service.preload_default_model()
            except Exception as exc:
                logger.warning(
                    "Could not preload default Whisper model '%s': %s",
                    settings.WHISPER_MODEL_SIZE,
                    exc,
                )

        try:
            yield
        finally:
            engine.dispose()

    application = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="AI-Powered Audio Intelligence and Transcription Platform",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.exception_handler(VoxScriptError)
    async def voxscript_exception_handler(
        _request: Request, exc: VoxScriptError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "detail": exc.message,
                "error_code": exc.error_code,
                "details": exc.details,
            },
        )

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(
        _request: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception("Unhandled error during request processing: %s", exc)
        return JSONResponse(
            status_code=500,
            content={
                "detail": "An unexpected internal server error occurred.",
                "error_code": "internal_error",
            },
        )

    application.include_router(health_router, prefix=settings.API_V1_PREFIX)
    application.include_router(transcription_router, prefix=settings.API_V1_PREFIX)

    return application


app = create_app()
