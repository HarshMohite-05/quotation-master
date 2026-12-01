from __future__ import annotations

from pathlib import Path

SUPPORTED_DOCUMENT_TYPES = {
    ".pdf": "PDF Document",
    ".docx": "Word Document",
    ".doc": "Word Document (Legacy)",
    ".png": "PNG Image",
    ".jpg": "JPEG Image",
    ".jpeg": "JPEG Image",
}


def validate_vendor_file(filename: str, file_bytes: bytes, max_mb: int = 25) -> tuple[bool, str]:
    """Validates file extension and size. Returns (is_valid, error_message)."""
    if not file_bytes:
        return False, "Uploaded file is empty."

    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_DOCUMENT_TYPES:
        allowed = ", ".join(SUPPORTED_DOCUMENT_TYPES.keys())
        return False, f"Unsupported file extension '{ext}'. Supported formats: {allowed}"

    size_mb = len(file_bytes) / (1024 * 1024)
    if size_mb > max_mb:
        return False, f"File size ({size_mb:.1f} MB) exceeds maximum allowed limit of {max_mb} MB."

    # Validate header magic bytes
    if ext == ".pdf" and not file_bytes.startswith(b"%PDF"):
        return False, "File does not appear to be a valid PDF document."

    if ext == ".docx" and not file_bytes.startswith(b"PK\x03\x04"):
        return False, "File does not appear to be a valid DOCX document."

    return True, ""
