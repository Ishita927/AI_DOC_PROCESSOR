from typing import Literal, TypedDict

from backend.services.unified_llm import UnifiedLLM
from backend.utils.errors import DocumentProcessingError

DocumentType = Literal["invoice", "resume", "kyc"]


class ClassificationResult(TypedDict):
    document_type: DocumentType
    confidence: float
    reason: str


class ClassificationService:
    """
    Classifies raw document text into one of:
    invoice, resume, or kyc — using GPT (OpenAI) or Gemini via UnifiedLLM.
    """

    def __init__(self, llm: UnifiedLLM | None = None, provider: str | None = None) -> None:
        self._llm = llm or UnifiedLLM(provider=provider)

    def classify_document_type(self, text: str) -> ClassificationResult:
        if not text or not text.strip():
            raise DocumentProcessingError("Cannot classify empty document text.")

        clipped_text = text.strip()[:12000]
        system_prompt = (
            "You are a strict document classifier. "
            "Classify the given text into exactly one type: invoice, resume, or kyc. "
            "Return only valid JSON with keys: document_type, confidence, reason. "
            "confidence must be a number between 0 and 1."
        )
        user_prompt = f"Document text:\n{clipped_text}"

        try:
            payload = self._llm.complete_json(system=system_prompt, user=user_prompt)
        except DocumentProcessingError:
            raise
        except Exception as e:  # pragma: no cover
            raise DocumentProcessingError(f"LLM classification failed: {e}") from e

        raw_type = str(payload.get("document_type", "")).strip().lower()
        if raw_type not in {"invoice", "resume", "kyc"}:
            raise DocumentProcessingError(f"Invalid predicted document type: {raw_type or 'unknown'}")

        try:
            confidence = float(payload.get("confidence", 0.0))
        except (TypeError, ValueError):
            confidence = 0.0
        confidence = max(0.0, min(1.0, confidence))

        reason = str(payload.get("reason", "")).strip() or "No reason provided."
        return {
            "document_type": raw_type,  # type: ignore[return-value]
            "confidence": confidence,
            "reason": reason,
        }
