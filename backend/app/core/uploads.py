import re
import uuid
from pathlib import Path

from fastapi import UploadFile

from app.core.config import get_settings
from app.core.exceptions import BusinessValidationError, PayloadTooLargeError

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_LOGO_BYTES = 2 * 1024 * 1024  # 2 MB
_CHUNK_SIZE = 1024 * 1024  # 1 MB


def detect_allowed_file_type(data: bytes) -> tuple[str, str]:
    """Inspect real file magic bytes and return (content_type, extension)."""
    if len(data) >= 8 and data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png", ".png"
    if len(data) >= 3 and data[:3] == b"\xff\xd8\xff":
        return "image/jpeg", ".jpg"
    if len(data) >= 6 and data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif", ".gif"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp", ".webp"
    if len(data) >= 5 and data[:5] == b"%PDF-":
        return "application/pdf", ".pdf"
    raise BusinessValidationError(
        "Unsupported file type. Only PNG, JPEG, GIF, WEBP images and PDF files are allowed."
    )


def detect_allowed_logo_type(data: bytes) -> tuple[str, str]:
    """Inspect real file magic bytes for company logos (PNG, JPEG, WEBP only)."""
    if len(data) >= 8 and data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png", ".png"
    if len(data) >= 3 and data[:3] == b"\xff\xd8\xff":
        return "image/jpeg", ".jpg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp", ".webp"
    raise BusinessValidationError(
        "Unsupported logo format. Only PNG, JPEG, and WEBP images are allowed."
    )


async def read_validated_logo_upload(upload: UploadFile) -> tuple[bytes, str, str]:
    """Read company logo upload with strict 2 MB cap and magic-byte validation."""
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(_CHUNK_SIZE)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_LOGO_BYTES:
            raise PayloadTooLargeError("Logo exceeds the maximum allowed size of 2 MB.")
        chunks.append(chunk)

    data = b"".join(chunks)
    if not data:
        raise BusinessValidationError("Uploaded logo file is empty.")

    content_type, ext = detect_allowed_logo_type(data)
    return data, content_type, ext


def sanitize_filename(raw_name: str | None, fallback_ext: str) -> str:
    if not raw_name:
        return f"attachment{fallback_ext}"
    # Strip any directory components and control characters.
    base = raw_name.replace("\\", "/").split("/")[-1]
    base = re.sub(r"[\x00-\x1f\x7f]+", "", base).strip()
    if not base or base in (".", ".."):
        return f"attachment{fallback_ext}"
    if len(base) > 255:
        stem = base[: 255 - len(fallback_ext)]
        base = f"{stem}{fallback_ext}"
    return base


async def read_validated_upload(upload: UploadFile) -> tuple[bytes, str, str, str]:
    """Read upload with strict 10 MB cap and validate real magic bytes."""
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(_CHUNK_SIZE)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_UPLOAD_BYTES:
            raise PayloadTooLargeError("File exceeds the maximum allowed size of 10 MB.")
        chunks.append(chunk)

    data = b"".join(chunks)
    if not data:
        raise BusinessValidationError("Uploaded file is empty.")

    content_type, ext = detect_allowed_file_type(data)
    original_filename = sanitize_filename(upload.filename, ext)
    return data, original_filename, content_type, ext


def get_upload_root() -> Path:
    root = Path(get_settings().upload_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def resolve_storage_path(storage_key: str) -> Path:
    root = get_upload_root()
    # Defense in depth: disallow separators and keep resolved path inside root.
    if "/" in storage_key or "\\" in storage_key or ".." in storage_key:
        raise BusinessValidationError("Invalid storage key.")
    target = (root / storage_key).resolve()
    if target.parent != root:
        raise BusinessValidationError("Invalid storage key.")
    return target


def save_upload_bytes(data: bytes, ext: str) -> str:
    storage_key = f"{uuid.uuid4().hex}{ext}"
    target = resolve_storage_path(storage_key)
    target.write_bytes(data)
    return storage_key


def delete_upload_file(storage_key: str) -> None:
    try:
        target = resolve_storage_path(storage_key)
        if target.exists():
            target.unlink()
    except OSError:
        # Best-effort cleanup so DB state stays consistent.
        pass
