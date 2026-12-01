from __future__ import annotations

from pathlib import Path

from storage.local import default_storage
from storage.paths import (
    asset_upload_path,
    plant_image_path,
    sanitize_filename,
    vendor_upload_path,
)

MAX_UPLOAD_SIZE_MB = 25
ALLOWED_VENDOR_EXTENSIONS = {".pdf", ".docx", ".doc", ".png", ".jpg", ".jpeg"}
ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}


def validate_file_size(file_bytes: bytes, max_mb: int = MAX_UPLOAD_SIZE_MB) -> bool:
    return len(file_bytes) <= max_mb * 1024 * 1024


def save_vendor_file(filename: str, file_bytes: bytes) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_VENDOR_EXTENSIONS:
        raise ValueError(f"Unsupported file format: {ext}. Allowed: {', '.join(sorted(ALLOWED_VENDOR_EXTENSIONS))}")
    if not validate_file_size(file_bytes):
        raise ValueError(f"File exceeds maximum allowed size of {MAX_UPLOAD_SIZE_MB}MB.")
    rel_path = vendor_upload_path(filename)
    return default_storage.save(rel_path, file_bytes)


def save_plant_image(filename: str, file_bytes: bytes) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValueError(f"Unsupported image format: {ext}. Allowed: {', '.join(sorted(ALLOWED_IMAGE_EXTENSIONS))}")
    rel_path = plant_image_path(filename)
    return default_storage.save(rel_path, file_bytes)


def save_seal_image(city: str, filename: str, file_bytes: bytes) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in {".png", ".jpg", ".jpeg"}:
        raise ValueError(f"Seal must be PNG or JPEG image.")
    rel_path = f"assets/seals/{city.lower()}{ext}"
    return default_storage.save(rel_path, file_bytes)


def save_signature_image(signatory_name: str, filename: str, file_bytes: bytes) -> str:
    ext = Path(filename).suffix.lower()
    clean_name = sanitize_filename(signatory_name).lower()
    rel_path = f"assets/signatures/{clean_name}{ext}"
    return default_storage.save(rel_path, file_bytes)
