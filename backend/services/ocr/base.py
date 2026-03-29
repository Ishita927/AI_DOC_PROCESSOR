from pathlib import Path
from typing import Protocol


class OCRProvider(Protocol):
    """Extract plain text from a file on disk (PDF, image, or UTF-8 text)."""

    name: str

    def extract_text(self, file_path: Path, *, original_filename: str | None = None) -> str: ...
