import os

from backend.utils.errors import UnsupportedDocumentTypeError


def extract_text_from_bytes(data: bytes, filename: str | None = None) -> str:
    """
    Minimal placeholder "parser".

    For now it supports UTF-8 text-like inputs. Non-text formats can be
    integrated later (e.g., PDF/DOCX parsing libraries).
    """

    ext = ""
    if filename:
        _, ext = os.path.splitext(filename.lower())

    # Text-like formats: decode directly.
    if ext in {".txt", ".md", ".csv", ""}:
        return data.decode("utf-8", errors="replace").strip()

    # Unsupported formats (keep a clear error so client can react).
    raise UnsupportedDocumentTypeError(f"Unsupported file type: {ext or 'unknown'}")

