from pathlib import Path
from typing import Tuple

from email import policy
from email.parser import BytesParser


def extract_first_document_from_eml(raw: bytes) -> Tuple[bytes, str] | None:
    """
    Return (payload_bytes, safe_filename) for the first PDF/image attachment, or None.
    """
    msg = BytesParser(policy=policy.default).parsebytes(raw)
    for part in msg.walk():
        disp = part.get_content_disposition()
        if disp != "attachment" and disp != "inline":
            continue
        fn = part.get_filename()
        if not fn:
            continue
        safe = Path(fn).name
        lower = safe.lower()
        if lower.endswith((".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".tif", ".webp", ".bmp")):
            payload = part.get_content()
            if isinstance(payload, bytes):
                return payload, safe
    return None
