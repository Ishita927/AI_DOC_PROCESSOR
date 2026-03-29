import json
import math
import os
import re
from pathlib import Path
from typing import Any

from backend.services.unified_llm import UnifiedLLM
from backend.utils.errors import DocumentProcessingError


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def _token_overlap_score(query: str, doc: str) -> float:
    q = set(re.findall(r"[a-z0-9]+", query.lower()))
    d = set(re.findall(r"[a-z0-9]+", doc.lower()))
    if not d:
        return 0.0
    return len(q & d) / max(1, math.sqrt(len(q) * len(d)))


class RAGSchemaService:
    def __init__(self, schemas_path: Path | None = None) -> None:
        path = schemas_path or (
            Path(__file__).resolve().parent.parent / "data" / "document_schemas.json"
        )
        if not path.is_file():
            raise DocumentProcessingError(f"Schema registry not found: {path}")
        raw = json.loads(path.read_text(encoding="utf-8"))
        self._schemas: list[dict[str, Any]] = list(raw.get("schemas", []))
        if not self._schemas:
            raise DocumentProcessingError("document_schemas.json has no schemas.")

    def select_schema(
        self,
        *,
        ocr_excerpt: str,
        document_type: str,
        use_embeddings: bool = True,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """
        Rank schema definitions against OCR + classification; return best schema and debug info.
        """
        doc_type = document_type.strip().lower()
        candidates = [s for s in self._schemas if doc_type in {t.lower() for t in s.get("doc_types", [])}]
        if not candidates:
            candidates = list(self._schemas)

        query = f"Document type: {document_type}.\nExcerpt:\n{ocr_excerpt[:4000]}"
        ranked: list[tuple[float, dict[str, Any]]] = []
        debug_method = "keywords"

        if use_embeddings and os.getenv("OPENAI_API_KEY"):
            try:
                q_emb = UnifiedLLM.embeddings_openai(query)
                for s in candidates:
                    blob = f"{s.get('title', '')} {s.get('description', '')}"
                    s_emb = UnifiedLLM.embeddings_openai(blob[:8000])
                    score = _cosine(q_emb, s_emb)
                    ranked.append((score, s))
                ranked.sort(key=lambda x: -x[0])
                debug_method = "openai_embeddings"
            except Exception:
                ranked = []
                debug_method = "keywords_fallback"

        if not ranked:
            for s in candidates:
                blob = f"{s.get('title', '')} {s.get('description', '')}"
                score = _token_overlap_score(query, blob)
                ranked.append((score, s))
            ranked.sort(key=lambda x: -x[0])

        best = ranked[0][1]
        debug = {
            "method": debug_method,
            "top_scores": [
                {"schema_id": s.get("id"), "score": round(sc, 4)} for sc, s in ranked[:5]
            ],
        }
        return best, debug
