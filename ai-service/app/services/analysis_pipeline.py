"""
Integrated end-to-end resume analysis pipeline service.

Orchestrates:
  1. Document text extraction (PDF / DOCX)
  2. Resume & job description parsing (concurrently in executor)
  3. ATS scoring, semantic matching, required/preferred skill gap analysis (concurrently)
  4. Grounded improvement recommendations
"""

import asyncio
import logging

from fastapi import HTTPException

from app.core.executor import run_in_thread
from app.core.file_validator import FileType
from app.schemas.analyze import (
    FullAnalysisResponse,
    PreferredSkillsDetail,
    SkillGapDetail,
)
from app.services.ats_scorer import AtsScorer
from app.services.document_extractor import DocumentExtractor
from app.services.job_parser import JobParser
from app.services.recommendation_engine import RecommendationEngine
from app.services.resume_parser import ResumeParser
from app.services.semantic_matcher import SemanticMatcher
from app.services.skill_gap_analyzer import SkillGapAnalyzer

logger = logging.getLogger(__name__)


class AnalysisPipeline:
    """Stateless orchestrator for full resume + job description analysis."""

    @staticmethod
    async def run(
        file_bytes: bytes,
        file_type: FileType,
        job_description: str,
        job_title: str | None = None,
        filename: str | None = None,
    ) -> FullAnalysisResponse:
        """
        Execute the full end-to-end analysis pipeline without blocking the event loop.

        Raises HTTP 422 if document text cannot be extracted.
        """
        # 1. Extract text from PDF or DOCX
        raw_text: str = await run_in_thread(
            DocumentExtractor.extract, file_bytes, file_type
        )
        if not raw_text.strip():
            raise HTTPException(
                status_code=422,
                detail=(
                    f"Could not extract text from {file_type.value.upper()}. "
                    "The file may be scanned, image-based, encrypted, or corrupted."
                ),
            )

        # 2. Parse resume and job description concurrently
        resume_coro = run_in_thread(ResumeParser.parse, raw_text)
        job_coro = run_in_thread(JobParser.parse, job_description, title=job_title)
        parsed_resume, parsed_job = await asyncio.gather(resume_coro, job_coro)

        # 3. Run scoring & skill-gap tasks concurrently
        ats_coro = run_in_thread(AtsScorer.score, raw_text, job_description)
        semantic_coro = run_in_thread(
            SemanticMatcher.similarity, raw_text, job_description
        )
        required_gap_coro = run_in_thread(
            SkillGapAnalyzer.analyze, parsed_resume.skills, parsed_job.required_skills
        )
        preferred_gap_coro = run_in_thread(
            SkillGapAnalyzer.analyze, parsed_resume.skills, parsed_job.preferred_skills
        )

        ats_result, semantic_raw, required_gap, preferred_gap = await asyncio.gather(
            ats_coro, semantic_coro, required_gap_coro, preferred_gap_coro
        )

        # Exclude preferred job skills from additional resume skills so matched
        # preferred skills are never duplicated across both categories.
        preferred_keys = {
            s.strip().lower() for s in parsed_job.preferred_skills if s.strip()
        }
        if preferred_keys:
            required_gap = SkillGapDetail(
                matching=required_gap.matching,
                missing=required_gap.missing,
                additional=[
                    s
                    for s in required_gap.additional
                    if s.strip().lower() not in preferred_keys
                ],
                match_rate=required_gap.match_rate,
            )

        # Preserve existing overall score methodology exactly:
        # 50% ATS total + 30% semantic similarity + 20% required skill match rate
        overall_score = round(
            ats_result.total * 0.5
            + semantic_raw * 100 * 0.3
            + required_gap.match_rate * 100 * 0.2
        )
        semantic_score = round(semantic_raw * 100, 2)

        preferred_detail = PreferredSkillsDetail(
            preferred_skills=parsed_job.preferred_skills,
            matching=preferred_gap.matching,
            missing=preferred_gap.missing,
        )

        recommendations = RecommendationEngine.generate(
            resume=parsed_resume,
            job=parsed_job,
            ats_score=ats_result,
            semantic_score=semantic_score,
            skill_gap=required_gap,
            preferred_skills=preferred_detail,
            job_text=job_description,
        )

        logger.info(
            "Full analysis complete — file=%r type=%s overall=%d ATS=%d semantic=%.2f match_rate=%.2f",
            filename,
            file_type.value,
            overall_score,
            ats_result.total,
            semantic_score,
            required_gap.match_rate,
        )

        return FullAnalysisResponse(
            overall_score=min(overall_score, 100),
            ats_score=ats_result,
            semantic_score=semantic_score,
            skill_gap=required_gap,
            preferred_skills=preferred_detail,
            resume=parsed_resume,
            job=parsed_job,
            recommendations=recommendations,
        )
