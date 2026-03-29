import re
from pathlib import Path

from backend.schemas.upload import UploadResponse
from backend.utils.storage import save_upload_file


class UploadService:
    async def save_pdf_or_image(
        self,
        *,
        upload_file,
        mode: str = "basic",
        doc_type: str | None = None,
    ) -> UploadResponse:
        # Store uploads under the repo root so the returned path is consistent.
        repo_root = Path(__file__).resolve().parents[2]
        uploads_dir = repo_root / "uploads"

        allowed_extensions = {".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".bmp", ".webp"}

        # Save and return a relative file path.
        safe_mode = re.sub(r"[^A-Za-z0-9_-]", "_", mode or "basic")[:64]
        document_id, rel_path = await save_upload_file(
            upload_file=upload_file,
            uploads_dir=uploads_dir,
            allowed_extensions=allowed_extensions,
            subdir=safe_mode,
        )

        # Optionally allow caller overrides; we keep it simple for now.
        resolved_doc_type = doc_type or upload_file.content_type or "file"

        return UploadResponse(
            status="success",
            document_id=document_id,
            file_path=rel_path,
        )

