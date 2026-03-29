from typing import Optional

from pydantic import BaseModel, Field


class ClassifyRequest(BaseModel):
    text: str = Field(..., min_length=1)
    llm_provider: Optional[str] = Field(
        None, description="openai or gemini; defaults to LLM_PROVIDER env"
    )


class ClassifyResponse(BaseModel):
    document_type: str
    confidence: float
    reason: str
