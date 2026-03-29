import os
from pathlib import Path

from backend.services.ocr_service import OCRService
from backend.utils.errors import DocumentProcessingError, UnsupportedDocumentTypeError
from backend.utils.parsers import extract_text_from_bytes


class TesseractOCRProvider:
    name = "tesseract"

    def extract_text(self, file_path: Path, *, original_filename: str | None = None) -> str:
        data = file_path.read_bytes()
        fn = original_filename or file_path.name
        _, ext = os.path.splitext((fn or "").lower())
        if ext in {".txt", ".md", ".csv"}:
            return extract_text_from_bytes(data, filename=fn)
        try:
            return OCRService(lang="eng").ocr_bytes(data=data, filename=fn, lang="eng")
        except UnsupportedDocumentTypeError:
            raise
        except Exception as e:  # pragma: no cover
            raise DocumentProcessingError(str(e)) from e
