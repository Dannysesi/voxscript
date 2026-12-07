"""Safe temporary file management for uploaded and preprocessed audio."""

import logging
import shutil
from pathlib import Path
from typing import BinaryIO, Protocol
from uuid import uuid4

from app.core.exceptions import FileTooLargeError, ValidationError

logger = logging.getLogger(__name__)


class AsyncReadable(Protocol):
    """Protocol matching async file-like objects (such as FastAPI UploadFile)."""

    async def read(self, size: int = -1) -> bytes: ...


def generate_job_id() -> str:
    """Generate a unique server-side identifier for a transcription job."""
    return f"transcription_{uuid4().hex[:16]}"


def create_isolated_job_dir(base_dir: Path, job_id: str) -> Path:
    """Create an isolated per-job directory inside `base_dir`, preventing traversal."""
    resolved_base = base_dir.resolve()
    resolved_base.mkdir(parents=True, exist_ok=True)

    safe_job_id = Path(job_id).name
    if safe_job_id != job_id or not safe_job_id or safe_job_id in {".", ".."}:
        raise ValidationError("Invalid job identifier.")

    job_dir = (resolved_base / safe_job_id).resolve()
    if not job_dir.is_relative_to(resolved_base):
        raise ValidationError("Path traversal detected in job directory.")

    job_dir.mkdir(parents=True, exist_ok=True)
    return job_dir


def save_upload_stream(
    stream: BinaryIO,
    destination: Path,
    max_bytes: int,
    chunk_size: int = 1024 * 1024,
) -> int:
    """Write a binary stream to `destination` while enforcing `max_bytes`."""
    total_bytes = 0
    try:
        with open(destination, "wb") as out_file:
            while True:
                chunk = stream.read(chunk_size)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise FileTooLargeError(
                        f"Uploaded file exceeds maximum allowed size of {max_bytes} bytes.",
                        details={"max_bytes": max_bytes},
                    )
                out_file.write(chunk)
    except Exception:
        destination.unlink(missing_ok=True)
        raise

    if total_bytes == 0:
        destination.unlink(missing_ok=True)
        raise ValidationError("Uploaded audio file is empty.")

    return total_bytes


async def save_async_upload(
    upload: AsyncReadable,
    destination: Path,
    max_bytes: int,
    chunk_size: int = 1024 * 1024,
) -> int:
    """Write an async upload stream to `destination` while enforcing `max_bytes`."""
    total_bytes = 0
    try:
        with open(destination, "wb") as out_file:
            while True:
                chunk = await upload.read(chunk_size)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise FileTooLargeError(
                        f"Uploaded file exceeds maximum allowed size of {max_bytes} bytes.",
                        details={"max_bytes": max_bytes},
                    )
                out_file.write(chunk)
    except Exception:
        destination.unlink(missing_ok=True)
        raise

    if total_bytes == 0:
        destination.unlink(missing_ok=True)
        raise ValidationError("Uploaded audio file is empty.")

    return total_bytes


def cleanup_job_dir(job_dir: Path) -> None:
    """Remove temporary directory and all files created during processing."""
    try:
        if job_dir.exists():
            shutil.rmtree(job_dir, ignore_errors=False)
    except Exception as exc:
        logger.warning("Failed to clean up temporary directory %s: %s", job_dir, exc)
