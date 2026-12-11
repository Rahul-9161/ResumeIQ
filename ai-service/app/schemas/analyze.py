"""Pydantic schemas for analysis endpoints."""

from typing import List
from pydantic import BaseModel, Field

from app.schemas.parse import JobParseResponse, ResumeParseResponse


class AtsScoreDetail(BaseModel):
    total: int = Field(..., ge=0, le=100)
    keyword_match: int = Field(..., ge=0, le=100)
    format_score: int = Field(..., ge=0, le=100)
    section_score: int = Field(..., ge=0, le=100)


class SkillGapDetail(BaseModel):
    matching: List[str] = Field(default_factory=list)
    missing: List[str] = Field(default_factory=list)
    additional: List[str] = Field(default_factory=list)
    match_rate: float = Field(..., ge=0.0, le=1.0)


class PreferredSkillsDetail(BaseModel):
    """Comparison of candidate skills against job preferred/bonus skills."""
    preferred_skills: List[str] = Field(default_factory=list)
    matching: List[str] = Field(default_factory=list)
    missing: List[str] = Field(default_factory=list)


class AnalysisRequest(BaseModel):
    resume_text: str = Field(..., min_length=10)
    job_text: str = Field(..., min_length=10)
    resume_skills: List[str] = Field(default_factory=list)
    job_required_skills: List[str] = Field(default_factory=list)


class AnalysisResponse(BaseModel):
    overall_score: int = Field(..., ge=0, le=100)
    ats_score: AtsScoreDetail
    semantic_score: float = Field(..., ge=0.0, le=100.0)
    skill_gap: SkillGapDetail
    recommendations: List[str] = Field(default_factory=list)


class FullAnalysisResponse(BaseModel):
    """Unified Phase 2 response returned by POST /api/v1/analyze/full."""
    overall_score: int = Field(..., ge=0, le=100)
    ats_score: AtsScoreDetail
    semantic_score: float = Field(..., ge=0.0, le=100.0)
    skill_gap: SkillGapDetail
    preferred_skills: PreferredSkillsDetail
    resume: ResumeParseResponse
    job: JobParseResponse
    recommendations: List[str] = Field(default_factory=list)
