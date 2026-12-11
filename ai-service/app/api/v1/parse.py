"""
Resume and job description parsing endpoints.
Extracts structured data from PDF files and plain text.

Validation order for uploaded files
------------------------------------
1. Streaming size enforcement:
   Enforced at ASGI middleware level before large file chunks are buffered.
2. In-depth file size check:
   Application-level secondary guard confirming len(content) <= MAX_UPLOAD_SIZE_MB.
3. Magic bytes:
   detect_file_type() inspects the real file header bytes (%PDF).
   Rejects with HTTP 415 if bytes do not match a supported PDF type.
4. CPU-bound work (PDF extraction + NLP parsing) is offloaded to the shared
   ThreadPoolExecutor via run_in_thread() so the asyncio event loop is not blocked.
"""

import logging

from fastapi import APIRouter, File, HTTPException, Security, UploadFile

from app.config import settings
from app.core.executor import run_in_thread
from app.core.file_validator import FileType, read_validated_upload
from app.core.security import verify_api_key
from app.schemas.parse import (
    JobParseRequest,
    JobParseResponse,
    ResumeParseResponse,
)
from app.services.job_parser import JobParser
from app.services.pdf_extractor import PdfExtractor
from app.services.resume_parser import ResumeParser

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post(
    "/resume",
    response_model=ResumeParseResponse,
    summary="Parse a PDF resume",
    description="Accepts a PDF file and returns structured resume data.",
)
async def parse_resume(
    file: UploadFile = File(...),
    _: str = Security(verify_api_key),
) -> ResumeParseResponse:
    """
    Validate, extract, and parse a resume PDF.

    Validation steps:
      1. Streaming size limit (enforced at middleware level)
      2. Application-level file size check
      3. Magic-byte signature confirms PDF
      4. Text extraction succeeds (non-empty output)
    CPU-bound extraction and parsing are offloaded to the thread executor.
    """
    # ── 1 & 2. Safe upload read, size guard, extension & magic-byte validation ─
    content, _ = await read_validated_upload(
        file=file,
        allowed_types=(FileType.PDF,),
        max_bytes=settings.max_upload_size_bytes,
        max_mb=settings.MAX_UPLOAD_SIZE_MB,
    )

    # ── 3. Text extraction (CPU-bound -> executor) ─────────────────────────────
    raw_text: str = await run_in_thread(PdfExtractor.extract, content)

    if not raw_text.strip():
        raise HTTPException(
            status_code=422,
            detail=(
                "Could not extract text from PDF. "
                "The file may be scanned, image-based, or encrypted."
            ),
        )

    # ── 4. Parsing (CPU-bound -> executor) ────────────────────────────────────
    parsed: ResumeParseResponse = await run_in_thread(ResumeParser.parse, raw_text)

    logger.info(
        "Resume parsed: filename=%r chars=%d skills=%d",
        file.filename,
        len(raw_text),
        len(parsed.skills),
    )
    return parsed


@router.post(
    "/job",
    response_model=JobParseResponse,
    summary="Parse a job description",
    description="Accepts plain-text job description and extracts structured requirements.",
)
async def parse_job(
    request: JobParseRequest,
    _: str = Security(verify_api_key),
) -> JobParseResponse:
    """
    Parse a plain-text job description.

    CPU-bound NLP work is offloaded to the thread executor.
    Input validation (min_length=50) is handled by the Pydantic schema.
    """
    parsed: JobParseResponse = await run_in_thread(
        JobParser.parse, request.text, title=request.title
    )
    logger.info(
        "Job description parsed: chars=%d required_skills=%d preferred_skills=%d",
        len(request.text),
        len(parsed.required_skills),
        len(parsed.preferred_skills),
    )
    return parsed
