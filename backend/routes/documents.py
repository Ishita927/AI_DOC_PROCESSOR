from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from backend.db.deps import get_db
from backend.schemas.classify import ClassifyRequest, ClassifyResponse
from backend.schemas.process import ProcessResponse
from backend.schemas.upload import UploadResponse
from backend.services.classification_service import ClassificationService
from backend.services.document_service import DocumentService
from backend.services.pipeline_service import PipelineService
from backend.services.upload_service import UploadService
from backend.services.unified_llm import UnifiedLLM
from backend.utils.errors import DocumentProcessingError, UnsupportedDocumentTypeError

router = APIRouter(prefix="/documents", tags=["documents"])
public_router = APIRouter(tags=["documents"])


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.post("/classify", response_model=ClassifyResponse)
def classify_document(req: ClassifyRequest) -> ClassifyResponse:
    """Classify document text as invoice, resume, or KYC using an LLM."""
    try:
        llm = UnifiedLLM(provider=req.llm_provider)
        result = ClassificationService(llm=llm).classify_document_type(req.text)
        return ClassifyResponse(**result)
    except DocumentProcessingError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        ) from e
    except Exception as e:  # pragma: no cover
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Classification failed.",
        ) from e


@router.post("/process", response_model=ProcessResponse)
async def process_document(
    file: UploadFile = File(...),
    mode: str = Form("basic"),
    doc_type: str | None = Form(None),
) -> ProcessResponse:
    """
    Upload a document and extract text.

    Current behavior:
    - `.txt`, `.md`, `.csv` are treated as UTF-8 text and decoded
    - `.pdf` and common image formats are OCR'd via Tesseract (pytesseract)
    """

    data = await file.read()
    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")

    try:
        result = DocumentService().process_document(
            data=data,
            filename=file.filename,
            mode=mode,
            doc_type=doc_type,
        )
    except UnsupportedDocumentTypeError as e:
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=str(e)) from e
    except DocumentProcessingError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e)) from e
    except Exception as e:  # pragma: no cover
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal error") from e

    return ProcessResponse(**result)


@router.post("/upload", response_model=UploadResponse)
async def upload_pdf_or_image(
    file: UploadFile = File(...),
    mode: str = Form("basic"),
    doc_type: str | None = Form(None),
) -> UploadResponse:
    """
    Upload a PDF or image and return the server-side saved file path.
    """

    # Best-effort empty check (without consuming data for the saver).
    try:
        first = await file.read(1)
        await file.seek(0)
    except Exception:
        # If seek/read isn't supported in some deployment, continue and let
        # the save layer validate.
        first = b""

    if not first:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")

    try:
        return await UploadService().save_pdf_or_image(upload_file=file, mode=mode, doc_type=doc_type)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=str(e)) from e
    except Exception as e:  # pragma: no cover
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal error") from e


@router.get("/records")
def list_document_records(
    limit: int = 50,
    db: Session = Depends(get_db),
) -> list[dict]:
    return PipelineService(db).list_recent(limit=min(limit, 100))


@router.get("/record/{document_id}")
def get_document_record(
    document_id: str,
    db: Session = Depends(get_db),
) -> dict:
    data = PipelineService(db).get(document_id)
    if not data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    return data


@public_router.post("/upload", response_model=UploadResponse)
async def upload_pdf_or_image_public(
    file: UploadFile = File(...),
    mode: str = Form("basic"),
    doc_type: str | None = Form(None),
) -> UploadResponse:
    # Alias route for clients calling /upload directly.
    return await upload_pdf_or_image(file=file, mode=mode, doc_type=doc_type)

