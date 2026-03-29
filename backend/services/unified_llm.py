import json
import os
from typing import Any

from backend.utils.errors import DocumentProcessingError


class UnifiedLLM:
    """
    JSON-oriented completions: OpenAI (GPT) or Google Gemini.
    Env: LLM_PROVIDER = openai | gemini
    """

    def __init__(self, provider: str | None = None) -> None:
        self.provider = (provider or os.getenv("LLM_PROVIDER", "openai")).lower().strip()
        self._openai_client = None
        self._openai_model: str | None = None
        self._gemini_model = None

        if self.provider == "openai":
            from openai import OpenAI

            key = os.getenv("OPENAI_API_KEY")
            if not key:
                raise DocumentProcessingError("OPENAI_API_KEY is required when LLM_PROVIDER=openai.")
            kwargs: dict[str, Any] = {"api_key": key}
            base = os.getenv("OPENAI_BASE_URL")
            if base:
                kwargs["base_url"] = base
            self._openai_client = OpenAI(**kwargs)
            self._openai_model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        elif self.provider == "gemini":
            try:
                import google.generativeai as genai
            except ImportError as e:  # pragma: no cover
                raise DocumentProcessingError("Install google-generativeai for Gemini.") from e
            key = os.getenv("GEMINI_API_KEY")
            if not key:
                raise DocumentProcessingError("GEMINI_API_KEY is required when LLM_PROVIDER=gemini.")
            genai.configure(api_key=key)
            model_name = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
            self._gemini_model = genai.GenerativeModel(model_name)
        else:
            raise DocumentProcessingError(f"Unknown LLM_PROVIDER: {self.provider}")

    def complete_json(self, *, system: str, user: str) -> dict[str, Any]:
        if self.provider == "openai":
            assert self._openai_client and self._openai_model
            try:
                response = self._openai_client.chat.completions.create(
                    model=self._openai_model,
                    temperature=0,
                    response_format={"type": "json_object"},
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                )
            except Exception as e:  # pragma: no cover
                raise DocumentProcessingError(f"OpenAI request failed: {e}") from e
            content = response.choices[0].message.content or "{}"
            try:
                return json.loads(content)
            except Exception as e:
                raise DocumentProcessingError("Invalid JSON from OpenAI.") from e

        assert self._gemini_model is not None
        try:
            import google.generativeai as genai
        except ImportError as e:  # pragma: no cover
            raise DocumentProcessingError("google-generativeai is not installed.") from e

        try:
            resp = self._gemini_model.generate_content(
                f"{system}\n\n{user}",
                generation_config=genai.GenerationConfig(
                    response_mime_type="application/json",
                    temperature=0,
                ),
            )
        except Exception as e:  # pragma: no cover
            raise DocumentProcessingError(f"Gemini request failed: {e}") from e
        text = (resp.text or "").strip() or "{}"
        try:
            return json.loads(text)
        except Exception as e:
            raise DocumentProcessingError("Invalid JSON from Gemini.") from e

    @staticmethod
    def embeddings_openai(text: str) -> list[float]:
        """Optional: text-embedding-3-small for RAG."""
        from openai import OpenAI

        key = os.getenv("OPENAI_API_KEY")
        if not key:
            raise DocumentProcessingError("OPENAI_API_KEY required for embeddings.")
        kwargs: dict[str, Any] = {"api_key": key}
        base = os.getenv("OPENAI_BASE_URL")
        if base:
            kwargs["base_url"] = base
        client = OpenAI(**kwargs)
        r = client.embeddings.create(
            model=os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"),
            input=text[:8000],
        )
        return list(r.data[0].embedding)
