"""FastAPI dependency providers backed by application state."""

from typing import Generator

from fastapi import Request
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.services.audio_service import AudioService
from app.services.metadata_service import MetadataService
from app.services.transcription_service import TranscriptionService


def get_app_settings(request: Request) -> Settings:
    """Return active application Settings."""
    settings = getattr(request.app.state, "settings", None)
    return settings if settings is not None else get_settings()


def get_db(request: Request) -> Generator[Session, None, None]:
    """Yield a scoped SQLAlchemy Session and close it after the request."""
    session_factory = request.app.state.session_factory
    db: Session = session_factory()
    try:
        yield db
    finally:
        db.close()


def get_audio_service(request: Request) -> AudioService:
    """Return the shared AudioService instance."""
    return request.app.state.audio_service


def get_metadata_service(request: Request) -> MetadataService:
    """Return the shared MetadataService instance."""
    return request.app.state.metadata_service


def get_transcription_service(request: Request) -> TranscriptionService:
    """Return the shared TranscriptionService instance."""
    return request.app.state.transcription_service
