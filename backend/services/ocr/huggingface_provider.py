import json
import os
from pathlib import Path

import httpx

from backend.utils.errors import DocumentProcessingError


class HuggingFaceOCRProvider:
    """
    Image / document OCR via Hugging Face Inference API.
    Set HF_TOKEN; optionally HF_OCR_MODEL (default: microsoft/trocr-base-printed).
    """

    name = "huggingface"

    def __init__(self) -> None:
        self._token = os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_HUB_TOKEN")
        if not self._token:
            raise DocumentProcessingError("Hugging Face OCR requires HF_TOKEN (or HUGGINGFACE_HUB_TOKEN).")
        self._model = os.getenv("HF_OCR_MODEL", "microsoft/trocr-base-printed")
        self._url = os.getenv(
            "HF_OCR_API_URL",
            f"https://api-inference.huggingface.co/models/{self._model}",
        )

    def extract_text(self, file_path: Path, *, original_filename: str | None = None) -> str:
        fn = (original_filename or file_path.name).lower()
        if fn.endswith((".txt", ".md", ".csv")):
            return file_path.read_text(encoding="utf-8", errors="replace")

        # PDF: render pages to PNG and run OCR per page (reuses pymupdf only for rasterization).
        if fn.endswith(".pdf"):
            return self._ocr_pdf(file_path)
        return self._ocr_image_file(file_path)

    def _infer_image_bytes(self, image_bytes: bytes) -> str:
        headers = {"Authorization": f"Bearer {self._token}"}
        with httpx.Client(timeout=120.0) as client:
            r = client.post(self._url, headers=headers, content=image_bytes)
            if r.status_code == 503:
                raise DocumentProcessingError(
                    "Hugging Face model is loading; retry in a few seconds (HTTP 503)."
                )
            if not r.is_success:
                raise DocumentProcessingError(f"Hugging Face API error: {r.status_code} {r.text[:500]}")
            try:
                data = r.json()
            except Exception:
                data = r.text
        return self._parse_hf_response(data)

    def _parse_hf_response(self, data: object) -> str:
        if isinstance(data, str):
            return data.strip()
        if isinstance(data, list) and data:
            first = data[0]
            if isinstance(first, dict):
                if "generated_text" in first:
                    return str(first["generated_text"]).strip()
                if "text" in first:
                    return str(first["text"]).strip()
        if isinstance(data, dict):
            if "generated_text" in data:
                return str(data["generated_text"]).strip()
            if "text" in data:
                return str(data["text"]).strip()
            # summarization / other shapes
            if "summary_text" in data:
                return str(data["summary_text"]).strip()
        return json.dumps(data)[:8000]

    def _ocr_image_file(self, path: Path) -> str:
        return self._infer_image_bytes(path.read_bytes())

    def _ocr_pdf(self, path: Path) -> str:
        import pymupdf

        texts: list[str] = []
        zoom = 200 / 72.0
        doc = pymupdf.open(path)
        try:
            mat = pymupdf.Matrix(zoom, zoom)
            for page in doc:
                pix = page.get_pixmap(matrix=mat, alpha=False)
                png_bytes = pix.tobytes("png")
                texts.append(self._infer_image_bytes(png_bytes))
        finally:
            doc.close()
        return "\n".join(t for t in texts if t).strip()
