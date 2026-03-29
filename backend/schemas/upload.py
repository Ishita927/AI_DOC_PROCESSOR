from pydantic import BaseModel


class UploadResponse(BaseModel):
    status: str
    document_id: str
    file_path: str

