"""
Analysis orchestration endpoints — ATS scoring, semantic matching, skill gap.

Provides:
  - POST /api/v1/analyze/      : Backward-compatible pre-parsed text & skill analysis.
  - POST /api/v1/analyze/full  : Integrated end-to-end PDF/DOCX + job description analysis.
"""

import asyncio
import logging
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, Security, UploadFile

from app.config import settings
from app.core.executor import run_in_thread
from app.core.file_validator import FileType, read_validated_upload
from app.core.security import verify_api_key
from app.schemas.analyze import (
    AnalysisRequest,
    AnalysisResponse,
    FullAnalysisResponse,
)
from app.services.analysis_pipeline import AnalysisPipeline
from app.services.ats_scorer import AtsScorer
from app.services.semantic_matcher import SemanticMatcher
from app.services.skill_gap_analyzer import SkillGapAnalyzer

logger = logging.getLogger(__name__)
router = APIRouter()

_MIN_JOB_DESCRIPTION_CHARS = 50


@router.post(
    "/",
    response_model=AnalysisResponse,
    summary="Run full resume analysis",
    description="Runs ATS scoring, semantic matching, and skill gap analysis.",
)
async def analyze(
    request: AnalysisRequest,
    _: str = Security(verify_api_key),
) -> AnalysisResponse:
    """
    Orchestrate the full analysis pipeline (backward-compatible JSON endpoint).

    ATS scoring, semantic similarity, and skill-gap analysis are all offloaded
    to the shared executor and awaited concurrently with asyncio.gather.
    """
    ats_coro = run_in_thread(AtsScorer.score, request.resume_text, request.job_text)
    semantic_coro = run_in_thread(
        SemanticMatcher.similarity, request.resume_text, request.job_text
    )
    skill_gap_coro = run_in_thread(
        SkillGapAnalyzer.analyze, request.resume_skills, request.job_required_skills
    )

    ats_result, semantic_score, skill_gap = await asyncio.gather(
        ats_coro, semantic_coro, skill_gap_coro
    )

    overall_score = round(
        ats_result.total * 0.5
        + semantic_score * 100 * 0.3
        + skill_gap.match_rate * 100 * 0.2
    )

    logger.info(
        "Analysis complete — overall: %d, ATS: %d, semantic: %.2f, skill_match: %.2f",
        overall_score,
        ats_result.total,
        semantic_score,
        skill_gap.match_rate,
    )

    return AnalysisResponse(
        overall_score=overall_score,
        ats_score=ats_result,
        semantic_score=round(semantic_score * 100, 2),
        skill_gap=skill_gap,
    )


@router.post(
    "/full",
    response_model=FullAnalysisResponse,
    summary="Run integrated resume file and job description analysis",
    description=(
        "Accepts a PDF or DOCX resume upload and plain-text job description, "
        "validates inputs, extracts structured data, evaluates ATS & semantic scores, "
        "analyzes required and preferred skill gaps, and returns recommendations."
    ),
)
async def analyze_full(
    file: UploadFile = File(..., description="Resume file in PDF or DOCX format"),
    job_description: str = Form(..., description="Job description text (minimum 50 characters)"),
    job_title: Optional[str] = Form(None, description="Optional explicit job title"),
    _: str = Security(verify_api_key),
) -> FullAnalysisResponse:
    """Integrated end-to-end resume & job description analysis controller."""
    cleaned_jd = job_description.strip()
    if len(cleaned_jd) < _MIN_JOB_DESCRIPTION_CHARS:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Job description must contain at least {_MIN_JOB_DESCRIPTION_CHARS} "
                "non-whitespace characters."
            ),
        )

    content, file_type = await read_validated_upload(
        file=file,
        allowed_types=(FileType.PDF, FileType.DOCX),
        max_bytes=settings.max_upload_size_bytes,
        max_mb=settings.MAX_UPLOAD_SIZE_MB,
    )

    return await AnalysisPipeline.run(
        file_bytes=content,
        file_type=file_type,
        job_description=cleaned_jd,
        job_title=job_title,
        filename=file.filename,
    )
