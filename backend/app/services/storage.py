"""Safe local file validation and storage outside public web root."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from backend.app.core.config import settings

ALLOWED_MIME_TYPES = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/tiff": ".tiff",
}


class MediaValidationError(ValueError):
    """Raised when an uploaded image fails signature, size, or dimension checks."""


@dataclass(frozen=True)
class StoredImageInfo:
    storage_key: str
    full_path: Path
    mime_type: str
    file_size: int
    width: int
    height: int


def _detect_signature(raw: bytes) -> str | None:
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if raw.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if raw.startswith((b"II*\x00", b"MM\x00*")):
        return "image/tiff"
    return None


def validate_and_store_image(raw: bytes, declared_mime: str | None) -> StoredImageInfo:
    """Validate file size, magic-byte signature, and pixel dimensions before persisting."""
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(raw) == 0:
        raise MediaValidationError("Uploaded file is empty.")
    if len(raw) > max_bytes:
        raise MediaValidationError(f"Uploaded file exceeds {settings.max_upload_mb} MB limit.")

    detected_mime = _detect_signature(raw)
    if detected_mime not in ALLOWED_MIME_TYPES:
        raise MediaValidationError("Unsupported file signature. Allowed formats: PNG, JPEG, TIFF.")
    if declared_mime and declared_mime in ALLOWED_MIME_TYPES and declared_mime != detected_mime:
        raise MediaValidationError("Declared MIME type does not match file signature.")

    try:
        with Image.open(BytesIO(raw)) as img:
            img.verify()
        with Image.open(BytesIO(raw)) as img:
            width, height = img.size
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise MediaValidationError("Malformed or unsafe image file.") from exc

    if width * height > settings.max_image_pixels:
        raise MediaValidationError("Image pixel dimensions exceed safety limit.")

    ext = ALLOWED_MIME_TYPES[detected_mime]
    storage_key = f"{uuid.uuid4().hex}{ext}"
    settings.ensure_runtime_dirs()
    dest = settings.upload_dir / storage_key
    dest.write_bytes(raw)

    return StoredImageInfo(
        storage_key=storage_key,
        full_path=dest,
        mime_type=detected_mime,
        file_size=len(raw),
        width=width,
        height=height,
    )

