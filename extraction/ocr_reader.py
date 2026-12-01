from __future__ import annotations

import io
import shutil
from abc import ABC, abstractmethod
from typing import Any

from PIL import Image


class OCRProvider(ABC):
    @abstractmethod
    def extract_text_from_image(self, image_bytes: bytes) -> tuple[bool, str, float]:
        """Returns (success, text, confidence_score)."""
        pass


class TesseractOCRProvider(OCRProvider):
    def __init__(self) -> None:
        self.is_available = bool(shutil.which("tesseract"))

    def extract_text_from_image(self, image_bytes: bytes) -> tuple[bool, str, float]:
        if not self.is_available:
            return (
                False,
                "OCR engine (tesseract) is not installed on this system. You may enter the quotation details manually.",
                0.0,
            )
        try:
            import pytesseract

            img = Image.open(io.BytesIO(image_bytes))
            text = pytesseract.image_to_string(img)
            conf_data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
            confs = [int(c) for c in conf_data.get("conf", []) if str(c).isdigit() and int(c) >= 0]
            avg_conf = (sum(confs) / len(confs) / 100.0) if confs else 0.7
            return True, text.strip(), avg_conf
        except Exception as e:
            return (
                False,
                f"We could not reliably extract this document ({e}). You may retry or enter the quotation details manually.",
                0.0,
            )


# Default provider
default_ocr_provider = TesseractOCRProvider()


def perform_ocr_on_file(file_bytes: bytes, filename: str) -> dict[str, Any]:
    """Attempts OCR on an image or scanned document with fallback handling."""
    ext = filename.lower().split(".")[-1]
    if ext in ("png", "jpg", "jpeg", "webp"):
        success, text, conf = default_ocr_provider.extract_text_from_image(file_bytes)
        return {
            "success": success,
            "text": text,
            "confidence": conf,
            "method": "tesseract_ocr" if success else "ocr_fallback",
        }

    # For PDF where direct text was empty
    return {
        "success": False,
        "text": "",
        "confidence": 0.0,
        "method": "unsupported_ocr_target",
        "message": "We could not reliably extract this document. You may retry or enter the quotation details manually.",
    }
