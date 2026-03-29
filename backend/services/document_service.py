import os
import uuid

from backend.services.ocr_service import OCRService
from backend.utils.errors import DocumentProcessingError, UnsupportedDocumentTypeError
from backend.utils.parsers import extract_text_from_bytes


class DocumentService:
    def process_document(
        self,
        *,
        data: bytes,
        filename: str | None,
        mode: str = "basic",
        doc_type: str | None = None,
    ) -> dict:
        """
        Process an uploaded document and return extracted artifacts.

        Supports:
        - UTF-8 text files (`.txt`, `.md`, `.csv`)
        - PDFs and common image formats via OCR (Tesseract)
        """

        ext = ""
        if filename:
            _, ext = os.path.splitext(filename.lower())

        resolved_doc_type = doc_type or (ext.lstrip(".") if ext else None)

        image_exts = {".png", ".jpg", ".jpeg", ".tiff", ".bmp", ".webp"}

        try:
            if ext == ".pdf" or ext in image_exts:
                extracted = OCRService(lang="eng").ocr_bytes(data=data, filename=filename)
            else:
                extracted = extract_text_from_bytes(data, filename=filename)
        except UnsupportedDocumentTypeError:
            # Bubble up for the route to translate to 415.
            raise
        except DocumentProcessingError:
            raise
        except Exception as e:  # pragma: no cover
            raise DocumentProcessingError("Unexpected document parsing failure") from e

        if not extracted:
            raise DocumentProcessingError("No text could be extracted from the document.")

        document_id = str(uuid.uuid4())

        return {
            "status": "success",
            "document_id": document_id,
            "extracted_text": extracted,
            "metadata": {
                "filename": filename,
                "doc_type": resolved_doc_type,
                "mode": mode,
            },
        }

