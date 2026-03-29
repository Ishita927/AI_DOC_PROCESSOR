import os
import tempfile
from pathlib import Path

from backend.utils.errors import DocumentProcessingError, UnsupportedDocumentTypeError


class OCRService:
    """
    OCR extraction using Tesseract (via pytesseract).

    Notes for Windows setup:
    - You must have the `tesseract` executable installed and available in PATH,
      or set `TESSERACT_CMD` to the full path to `tesseract.exe`.
    - PDFs are rendered with PyMuPDF (no Poppler required). If PyMuPDF is
      missing, we fall back to pdf2image (requires Poppler on PATH).
    """

    def __init__(self, *, lang: str = "eng", tesseract_cmd: str | None = None) -> None:
        self.lang = lang
        self._pytesseract = None
        self._Image = None

        try:
            import pytesseract  # type: ignore
            from PIL import Image  # type: ignore
        except ImportError as e:  # pragma: no cover
            raise DocumentProcessingError(
                "OCR dependencies are missing. Install `pytesseract` and `Pillow` first."
            ) from e

        self._pytesseract = pytesseract
        self._Image = Image

        cmd = tesseract_cmd or os.getenv("TESSERACT_CMD")
        if cmd:
            self._pytesseract.pytesseract.tesseract_cmd = cmd

    def ocr_image_file(self, file_path: str | Path) -> str:
        file_path = Path(file_path)
        if not file_path.exists():
            raise DocumentProcessingError(f"OCR input file not found: {file_path}")

        # Load as RGB for more consistent OCR.
        with self._Image.open(file_path) as img:
            img = img.convert("RGB")
            return self._pytesseract.image_to_string(img, lang=self.lang).strip()

    def _ocr_pdf_with_pymupdf(self, file_path: Path, *, dpi: int) -> str:
        import fitz  # PyMuPDF

        texts: list[str] = []
        zoom = dpi / 72.0
        matrix = fitz.Matrix(zoom, zoom)

        doc = fitz.open(file_path)
        try:
            for page in doc:
                pix = page.get_pixmap(matrix=matrix, alpha=False)
                if pix.n == 4:
                    img = self._Image.frombytes(
                        "RGBA", (pix.width, pix.height), pix.samples
                    ).convert("RGB")
                else:
                    img = self._Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                texts.append(self._pytesseract.image_to_string(img, lang=self.lang).strip())
        finally:
            doc.close()

        return "\n".join(t for t in texts if t).strip()

    def _ocr_pdf_with_pdf2image(self, file_path: Path, *, dpi: int) -> str:
        from pdf2image import convert_from_path  # type: ignore

        pages = convert_from_path(str(file_path), dpi=dpi)
        texts: list[str] = []
        for page_img in pages:
            texts.append(self._pytesseract.image_to_string(page_img, lang=self.lang).strip())
        return "\n".join(t for t in texts if t).strip()

    def ocr_pdf_file(self, file_path: str | Path, *, dpi: int = 200) -> str:
        file_path = Path(file_path)
        if not file_path.exists():
            raise DocumentProcessingError(f"OCR input file not found: {file_path}")

        try:
            return self._ocr_pdf_with_pymupdf(file_path, dpi=dpi)
        except ImportError as e:
            try:
                return self._ocr_pdf_with_pdf2image(file_path, dpi=dpi)
            except ImportError:
                raise DocumentProcessingError(
                    "PDF OCR requires PyMuPDF. Install: pip install pymupdf "
                    "(or install pdf2image and add Poppler to your PATH)."
                ) from e
        except Exception as e:
            try:
                return self._ocr_pdf_with_pdf2image(file_path, dpi=dpi)
            except Exception:
                raise DocumentProcessingError(f"PDF OCR failed: {e}") from e

    def ocr_bytes(self, *, data: bytes, filename: str | None, lang: str | None = None) -> str:
        """
        Convenience wrapper to OCR directly from bytes.
        """

        resolved_lang = lang or self.lang
        if resolved_lang != self.lang:
            service = OCRService(lang=resolved_lang)
        else:
            service = self

        ext = ""
        if filename:
            _, ext = os.path.splitext(filename.lower())

        with tempfile.NamedTemporaryFile(delete=False, suffix=ext or ".img") as tmp:
            tmp_path = Path(tmp.name)
            tmp.write(data)

        try:
            if ext in {".png", ".jpg", ".jpeg", ".tiff", ".bmp", ".webp"}:
                return service.ocr_image_file(tmp_path)
            if ext == ".pdf":
                return service.ocr_pdf_file(tmp_path)

            raise UnsupportedDocumentTypeError(f"Unsupported file for OCR: {ext or 'unknown'}")
        finally:
            try:
                tmp_path.unlink(missing_ok=True)
            except Exception:
                # Best-effort cleanup.
                pass

