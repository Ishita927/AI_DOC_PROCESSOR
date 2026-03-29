import os
import shutil
from pathlib import Path
from uuid import uuid4

from starlette.concurrency import run_in_threadpool


_MIME_TO_EXT: dict[str, str] = {
    "application/pdf": ".pdf",
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/tiff": ".tiff",
    "image/bmp": ".bmp",
    "image/webp": ".webp",
}


def _safe_original_name(filename: str | None) -> str | None:
    if not filename:
        return None
    # Prevent path traversal by taking only the final component.
    return Path(filename).name or None


def _guess_extension(*, filename: str | None, content_type: str | None) -> str:
    original = Path(_safe_original_name(filename or "") or "").suffix.lower()
    if original:
        return original

    if content_type:
        return _MIME_TO_EXT.get(content_type.lower(), "")

    return ""


async def save_upload_file(
    *,
    upload_file,
    uploads_dir: Path,
    allowed_extensions: set[str],
    subdir: str | None = None,
) -> tuple[str, str]:
    """
    Saves the incoming upload to disk.

    Returns (document_id, relative_path).
    """

    uploads_dir = uploads_dir.resolve()
    dest_dir = uploads_dir if subdir is None else (uploads_dir / subdir)
    dest_dir.mkdir(parents=True, exist_ok=True)

    document_id = str(uuid4())
    ext = _guess_extension(filename=upload_file.filename, content_type=upload_file.content_type)
    ext = ext.lower()

    if ext not in allowed_extensions:
        raise ValueError(f"Unsupported file extension: {ext or 'unknown'}")

    # Store with a stable server-side name (UUID + original extension).
    dest_path = dest_dir / f"{document_id}{ext}"

    def _write() -> None:
        # shutil.copyfileobj writes until EOF from the given file object.
        with dest_path.open("wb") as f:
            shutil.copyfileobj(upload_file.file, f)

    await run_in_threadpool(_write)

    # Return a stable path (relative to repo root) so it works across environments.
    rel_path = os.path.relpath(str(dest_path), str(uploads_dir.parent))
    return document_id, rel_path.replace("\\", "/")

