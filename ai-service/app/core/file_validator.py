"""
File signature (magic-byte), extension, and size validation for uploaded files.

Why magic bytes and not just MIME type / extension?
---------------------------------------------------
A client can send any Content-Type header or filename extension. Trusting
them alone would allow a malicious upload (e.g., an executable disguised as
a PDF) to reach the extraction layer. Checking the actual content bytes AND
verifying extension consistency provides defense-in-depth.

Supported types
---------------
  PDF   : starts with b'%PDF'  (0x25 0x50 0x44 0x46)
  DOCX  : starts with b'PK'    (0x50 0x4B) and contains 'word/document.xml'
"""

import io
import logging
import zipfile
from enum import Enum
from pathlib import Path
from typing import Iterable, Optional

from fastapi import HTTPException, UploadFile, status

logger = logging.getLogger(__name__)

# Magic byte signatures
_PDF_MAGIC = b"%PDF"
_ZIP_MAGIC = b"PK"
_DOCX_MEMBER = "word/document.xml"


class FileType(str, Enum):
    PDF = "pdf"
    DOCX = "docx"
    UNKNOWN = "unknown"


def detect_file_type(data: bytes) -> FileType:
    """
    Detect the actual file type from the first bytes of *data*.

    Returns FileType.PDF, FileType.DOCX, or FileType.UNKNOWN.
    """
    if data[:4] == _PDF_MAGIC:
        return FileType.PDF

    if data[:2] == _ZIP_MAGIC:
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                if _DOCX_MEMBER in zf.namelist():
                    return FileType.DOCX
        except zipfile.BadZipFile:
            pass

    return FileType.UNKNOWN


def is_valid_pdf(data: bytes) -> bool:
    """Return True only when *data* begins with the PDF magic bytes."""
    return data[:4] == _PDF_MAGIC


def is_valid_docx(data: bytes) -> bool:
    """Return True only when *data* is a ZIP archive containing a DOCX structure."""
    return detect_file_type(data) == FileType.DOCX


def validate_file_bytes(
    content: bytes,
    allowed_types: Iterable[FileType],
    max_bytes: int,
    max_mb: int,
    filename: Optional[str] = None,
) -> FileType:
    """
    Validate uploaded bytes against size limits, extension, and magic bytes.

    Checks in order:
      1. Size <= max_bytes -> HTTP 413
      2. Non-empty payload -> HTTP 400
      3. Extension (when present) in allowed_types -> HTTP 415
      4. Magic-byte signature in allowed_types -> HTTP 415
      5. Extension (when present) matches detected magic-byte type -> HTTP 415
    """
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=(
                f"File size {len(content) // (1024 * 1024)} MB exceeds the "
                f"maximum allowed size of {max_mb} MB."
            ),
        )

    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    allowed = tuple(allowed_types)
    labels = "/".join(t.value.upper() for t in allowed)

    ext = Path(filename).suffix.lower() if filename else ""
    allowed_exts = {f".{t.value}" for t in allowed}
    if ext and ext not in allowed_exts:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported file extension '{ext}'. Only {labels} files are supported.",
        )

    actual_type = detect_file_type(content)
    if actual_type not in allowed:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=(
                f"Only {labels} files are supported. The uploaded file does not "
                f"have a valid {labels} signature."
            ),
        )

    if ext and ext != f".{actual_type.value}":
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=(
                f"File extension '{ext}' does not match detected "
                f"{actual_type.value.upper()} format."
            ),
        )

    return actual_type


async def read_validated_upload(
    file: UploadFile,
    allowed_types: Iterable[FileType],
    max_bytes: int,
    max_mb: int,
) -> tuple[bytes, FileType]:
    """Read an UploadFile safely, guarantee stream closure, and validate bytes."""
    try:
        content = await file.read()
    finally:
        await file.close()

    file_type = validate_file_bytes(
        content=content,
        allowed_types=allowed_types,
        max_bytes=max_bytes,
        max_mb=max_mb,
        filename=file.filename,
    )
    return content, file_type
