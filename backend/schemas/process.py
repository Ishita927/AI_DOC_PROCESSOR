from typing import Any, Dict, Optional

from pydantic import BaseModel, Field


class ProcessRequest(BaseModel):
    # This schema is for non-file JSON workflows (optional).
    # File-upload endpoint uses route-level parameters directly.
    doc_type: Optional[str] = None
    mode: str = "basic"
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ProcessMetadata(BaseModel):
    filename: Optional[str] = None
    doc_type: Optional[str] = None
    mode: str


class ProcessResponse(BaseModel):
    status: str
    document_id: str
    extracted_text: str
    metadata: ProcessMetadata

