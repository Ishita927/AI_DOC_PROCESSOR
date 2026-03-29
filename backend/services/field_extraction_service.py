import json
from typing import Any

from backend.services.unified_llm import UnifiedLLM
from backend.utils.errors import DocumentProcessingError


class FieldExtractionService:
    def __init__(self, llm: UnifiedLLM) -> None:
        self._llm = llm

    def extract(
        self,
        *,
        ocr_text: str,
        document_type: str,
        schema: dict[str, Any],
    ) -> dict[str, Any]:
        clipped = ocr_text.strip()[:14000]
        json_schema = schema.get("json_schema")
        if not json_schema:
            raise DocumentProcessingError("Selected schema is missing json_schema.")

        system = (
            "You extract structured fields from OCR text. "
            "Return ONLY valid JSON matching the provided JSON Schema shape (field names and nesting). "
            "Use null for unknown values. Do not include commentary."
        )
        user = (
            f"Document classification: {document_type}\n"
            f"JSON Schema (structure to follow):\n{json.dumps(json_schema, indent=2)}\n\n"
            f"OCR text:\n{clipped}"
        )
        data = self._llm.complete_json(system=system, user=user)
        if not isinstance(data, dict):
            raise DocumentProcessingError("Extraction model returned non-object JSON.")
        return data
