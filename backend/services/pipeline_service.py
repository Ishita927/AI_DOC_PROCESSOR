import re
import uuid
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db.models import DocumentRecord
from backend.services.classification_service import ClassificationService
from backend.services.field_extraction_service import FieldExtractionService
from backend.services.ocr import get_ocr_provider
from backend.services.rag_schema_service import RAGSchemaService
from backend.services.unified_llm import UnifiedLLM
from backend.services.validation_service import ValidationService
from backend.utils.email_ingest import extract_first_document_from_eml
from backend.utils.errors import DocumentProcessingError


def _append_step(steps: list[dict[str, Any]], name: str, status: str, detail: str | None = None) -> None:
    steps.append({"name": name, "status": status, "detail": detail})


class PipelineService:
    def __init__(self, db: Session) -> None:
        self._db = db

    def run(
        self,
        *,
        file_bytes: bytes,
        original_filename: str | None,
        ocr_provider_name: str,
        llm_provider_name: str,
        upload_subdir: str = "pipeline",
    ) -> dict[str, Any]:
        steps: list[dict[str, Any]] = []
        doc_id = str(uuid.uuid4())
        repo_root = Path(__file__).resolve().parents[2]
        upload_dir = repo_root / "uploads" / re.sub(r"[^A-Za-z0-9_-]", "_", upload_subdir)[:64]
        upload_dir.mkdir(parents=True, exist_ok=True)

        fn = Path(original_filename or "document").name
        lower = fn.lower()
        ingest_source = "upload"
        payload = file_bytes
        mime_type: str | None = None

        if lower.endswith(".eml"):
            extracted = extract_first_document_from_eml(file_bytes)
            if not extracted:
                raise DocumentProcessingError(
                    "No PDF/image attachment found in .eml. Forward the raw message with an attachment."
                )
            payload, fn = extracted
            ingest_source = "email_attachment"
            lower = fn.lower()

        ext = Path(lower).suffix or ".bin"
        if ext not in {".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".tif", ".bmp", ".webp", ".txt", ".md", ".csv"}:
            ext = ".bin"

        storage_path = upload_dir / f"{doc_id}{ext}"
        storage_path.write_bytes(payload)
        rel_path = storage_path.relative_to(repo_root).as_posix()

        record = DocumentRecord(
            id=doc_id,
            filename=fn,
            storage_path=rel_path,
            mime_type=mime_type,
            ingest_source=ingest_source,
            status="processing",
            pipeline_steps=[],
        )
        self._db.add(record)
        self._db.commit()

        try:
            ocr = get_ocr_provider(ocr_provider_name)
            record.ocr_provider = ocr.name
            ocr_text = ocr.extract_text(storage_path, original_filename=fn)
            if not (ocr_text and ocr_text.strip()):
                raise DocumentProcessingError("OCR returned empty text.")
            record.ocr_text = ocr_text
            _append_step(steps, "ocr", "ok", ocr.name)
            self._db.commit()

            llm = UnifiedLLM(provider=llm_provider_name)
            record.llm_provider = llm.provider
            cls_result = ClassificationService(llm=llm).classify_document_type(ocr_text)
            record.document_type = cls_result["document_type"]
            record.classification_confidence = cls_result["confidence"]
            record.classification_reason = cls_result["reason"]
            _append_step(steps, "classification", "ok", cls_result["document_type"])
            self._db.commit()

            rag = RAGSchemaService()
            schema, rag_debug = rag.select_schema(
                ocr_excerpt=ocr_text,
                document_type=cls_result["document_type"],
            )
            record.schema_id = schema.get("id")
            record.rag_debug = rag_debug
            _append_step(steps, "schema_rag", "ok", record.schema_id)
            self._db.commit()

            extractor = FieldExtractionService(llm)
            extracted = extractor.extract(
                ocr_text=ocr_text,
                document_type=cls_result["document_type"],
                schema=schema,
            )
            record.extracted_json = extracted
            _append_step(steps, "field_extraction", "ok", None)
            self._db.commit()

            validator = ValidationService()
            json_schema = schema.get("json_schema", {})
            normalized, val_errors = validator.validate_and_normalize(extracted, json_schema)
            record.normalized_json = normalized
            record.validation_errors = val_errors or []
            _append_step(
                steps,
                "validation",
                "ok" if not val_errors else "warning",
                None if not val_errors else "; ".join(val_errors[:5]),
            )
            record.pipeline_steps = steps
            record.status = "completed"
            self._db.commit()
        except Exception as e:
            record.status = "failed"
            record.error_message = str(e)
            record.pipeline_steps = steps
            self._db.commit()
            raise

        return self._document_to_api_dict(record)

    def _document_to_api_dict(self, record: DocumentRecord) -> dict[str, Any]:
        return {
            "document_id": record.id,
            "filename": record.filename,
            "ingest_source": record.ingest_source,
            "storage_path": record.storage_path,
            "ocr_provider": record.ocr_provider,
            "ocr_text_preview": (record.ocr_text or "")[:800],
            "classification": {
                "document_type": record.document_type,
                "confidence": record.classification_confidence,
                "reason": record.classification_reason,
            },
            "schema_id": record.schema_id,
            "rag": record.rag_debug,
            "extracted": record.extracted_json,
            "normalized": record.normalized_json,
            "validation_errors": record.validation_errors or [],
            "pipeline_steps": record.pipeline_steps or [],
            "status": record.status,
            "llm_provider": record.llm_provider,
        }

    def get(self, document_id: str) -> dict[str, Any] | None:
        row = self._db.get(DocumentRecord, document_id)
        if not row:
            return None
        return self._document_to_api_dict(row)

    def list_recent(self, limit: int = 50) -> list[dict[str, Any]]:
        stmt = (
            select(DocumentRecord)
            .order_by(DocumentRecord.created_at.desc())
            .limit(limit)
        )
        rows = list(self._db.scalars(stmt))
        return [self._document_to_api_dict(r) for r in rows]
