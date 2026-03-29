from pathlib import Path

from backend.services.ocr.base import OCRProvider
from backend.services.ocr.google_vision_provider import GoogleVisionOCRProvider
from backend.services.ocr.huggingface_provider import HuggingFaceOCRProvider
from backend.services.ocr.tesseract_provider import TesseractOCRProvider
from backend.utils.errors import DocumentProcessingError


def get_ocr_provider(name: str | None) -> OCRProvider:
    key = (name or "tesseract").strip().lower()
    if key in {"tesseract", "pytesseract"}:
        return TesseractOCRProvider()
    if key in {"google", "google_vision", "vision"}:
        return GoogleVisionOCRProvider()
    if key in {"huggingface", "hf", "hugging_face"}:
        return HuggingFaceOCRProvider()
    raise DocumentProcessingError(f"Unknown OCR provider: {name}")
