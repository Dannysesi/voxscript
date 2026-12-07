"""Application settings and environment configuration."""

from functools import lru_cache
from pathlib import Path
from typing import FrozenSet, List, Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

SUPPORTED_AUDIO_EXTENSIONS: FrozenSet[str] = frozenset(
    {".mp3", ".wav", ".m4a", ".flac", ".ogg"}
)
SUPPORTED_WHISPER_MODELS: FrozenSet[str] = frozenset(
    {"tiny", "base", "small", "medium", "large-v3"}
)
SUPPORTED_TASKS: FrozenSet[str] = frozenset({"transcribe"})


class Settings(BaseSettings):
    """Central configuration loaded from environment variables and `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # Application
    APP_NAME: str = "VoxScript"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    CORS_ORIGINS: List[str] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"]
    )

    # Whisper / ASR
    WHISPER_MODEL_SIZE: str = "base"
    WHISPER_DEVICE: str = "cpu"
    WHISPER_COMPUTE_TYPE: str = "int8"
    WHISPER_BEAM_SIZE: int = 5
    PRELOAD_WHISPER_MODEL: bool = True
    WHISPER_DOWNLOAD_ROOT: Optional[str] = None

    # Upload & Storage
    MAX_UPLOAD_SIZE_MB: int = Field(default=50, ge=1)
    TEMP_STORAGE_DIR: str = "storage/tmp"
    RETENTION_DELETE_TEMP_FILES: bool = True

    # Audio preprocessing targets (Whisper expects 16 kHz mono PCM)
    TARGET_SAMPLE_RATE: int = 16000
    TARGET_CHANNELS: int = 1

    # Database
    DATABASE_URL: str = "sqlite:///./storage/voxscript.db"

    # Execution / FFmpeg
    FFMPEG_PATH: Optional[str] = None
    REQUEST_TIMEOUT_SECONDS: int = Field(default=300, ge=1)

    @property
    def max_upload_size_bytes(self) -> int:
        """Maximum allowed upload size in bytes."""
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def temp_storage_path(self) -> Path:
        """Resolved path for isolated temporary audio files."""
        return Path(self.TEMP_STORAGE_DIR)


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
