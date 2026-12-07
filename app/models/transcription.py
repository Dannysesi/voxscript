"""SQLAlchemy model and database helpers for stored transcriptions."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy import JSON, DateTime, Engine, Float, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from app.schemas.transcription import (
    AudioMetadata,
    TranscriptSegment,
    TranscriptionResponse,
)


class Base(DeclarativeBase):
    """Base declarative class for SQLAlchemy ORM models."""


class TranscriptionRecord(Base):
    """Persistent record of a completed transcription job."""

    __tablename__ = "transcriptions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    language: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    language_probability: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    duration: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    transcript: Mapped[str] = mapped_column(Text, default="", nullable=False)
    segments_json: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    audio_metadata_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON, nullable=True
    )
    model_size: Mapped[str] = mapped_column(String(32), default="base", nullable=False)
    task: Mapped[str] = mapped_column(String(32), default="transcribe", nullable=False)
    processing_time_seconds: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    def to_schema(self) -> TranscriptionResponse:
        """Convert ORM record into a Pydantic TranscriptionResponse."""
        segments = [TranscriptSegment(**seg) for seg in (self.segments_json or [])]
        audio_metadata = (
            AudioMetadata(**self.audio_metadata_json)
            if self.audio_metadata_json
            else None
        )
        return TranscriptionResponse(
            id=self.id,
            status=self.status,
            filename=self.filename,
            language=self.language,
            language_probability=self.language_probability,
            duration=self.duration,
            transcript=self.transcript,
            segments=segments,
            model_size=self.model_size,
            task=self.task,
            processing_time_seconds=self.processing_time_seconds,
            audio_metadata=audio_metadata,
            created_at=self.created_at,
        )


def create_db_engine(database_url: str) -> Engine:
    """Create a SQLAlchemy engine, ensuring SQLite parent directories exist."""
    connect_args: Dict[str, Any] = {}
    if database_url.startswith("sqlite:///"):
        db_file = database_url.removeprefix("sqlite:///")
        if db_file and db_file != ":memory:":
            Path(db_file).parent.mkdir(parents=True, exist_ok=True)
        connect_args["check_same_thread"] = False

    return create_engine(database_url, connect_args=connect_args, future=True)


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create a configured SQLAlchemy sessionmaker."""
    return sessionmaker(bind=engine, autocommit=False, autoflush=False, class_=Session)


def init_db(engine: Engine) -> None:
    """Create database tables if they do not exist."""
    Base.metadata.create_all(bind=engine)
