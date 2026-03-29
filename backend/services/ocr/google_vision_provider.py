import os
from pathlib import Path

import pymupdf

from backend.utils.errors import DocumentProcessingError


class GoogleVisionOCRProvider:
    name = "google_vision"

    def __init__(self) -> None:
        try:
            from google.cloud import vision  # type: ignore
        except ImportError as e:  # pragma: no cover
            raise DocumentProcessingError(
                "Google Vision OCR requires `google-cloud-vision` and GCP credentials "
                "(e.g. GOOGLE_APPLICATION_CREDENTIALS)."
            ) from e
        self._vision = vision
        self._client = vision.ImageAnnotatorClient()

    def extract_text(self, file_path: Path, *, original_filename: str | None = None) -> str:
        fn = (original_filename or file_path.name).lower()
        if fn.endswith((".txt", ".md", ".csv")):
            return file_path.read_text(encoding="utf-8", errors="replace")

        if fn.endswith(".pdf"):
            return self._ocr_pdf(file_path)
        return self._ocr_image_file(file_path)

    def _ocr_image_file(self, path: Path) -> str:
        content = path.read_bytes()
        image = self._vision.Image(content=content)
        resp = self._client.document_text_detection(image=image)
        if resp.error.message:
            raise DocumentProcessingError(f"Vision API: {resp.error.message}")
        if resp.full_text_annotation and resp.full_text_annotation.text:
            return resp.full_text_annotation.text.strip()
        return ""

    def _ocr_pdf(self, path: Path) -> str:
        texts: list[str] = []
        zoom = 200 / 72.0
        doc = pymupdf.open(path)
        try:
            mat = pymupdf.Matrix(zoom, zoom)
            for page in doc:
                pix = page.get_pixmap(matrix=mat, alpha=False)
                png_bytes = pix.tobytes("png")
                image = self._vision.Image(content=png_bytes)
                resp = self._client.document_text_detection(image=image)
                if resp.full_text_annotation and resp.full_text_annotation.text:
                    texts.append(resp.full_text_annotation.text.strip())
        finally:
            doc.close()
        return "\n".join(t for t in texts if t).strip()
