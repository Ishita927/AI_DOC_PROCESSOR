from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from backend.db.deps import get_db
from backend.services.pipeline_service import PipelineService
from backend.utils.errors import DocumentProcessingError

router = APIRouter(prefix="/pipeline", tags=["pipeline"])


@router.post("/process")
async def run_full_pipeline(
    file: UploadFile = File(...),
    ocr_provider: str = Form("tesseract"),
    llm_provider: str = Form("openai"),
    upload_subdir: str = Form("pipeline"),
    db: Session = Depends(get_db),
) -> dict:
    """
    End-to-end: upload (PDF / image / .eml with attachment) → OCR → classify → RAG schema
    → extract → validate → persist → JSON.
    """
    data = await file.read()
    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Empty file.")

    try:
        return PipelineService(db).run(
            file_bytes=data,
            original_filename=file.filename,
            ocr_provider_name=ocr_provider,
            llm_provider_name=llm_provider,
            upload_subdir=upload_subdir,
        )
    except DocumentProcessingError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        ) from e
    except Exception as e:  # pragma: no cover
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Pipeline failed: {e}",
        ) from e
