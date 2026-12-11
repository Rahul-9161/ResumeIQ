"""Pydantic schemas for parse endpoints."""

from pydantic import BaseModel, Field
from typing import List, Optional


class ExperienceEntry(BaseModel):
    title: Optional[str] = None
    company: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    description: Optional[str] = None


class EducationEntry(BaseModel):
    degree: Optional[str] = None
    institution: Optional[str] = None
    year: Optional[str] = None


class ProjectEntry(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    technologies: List[str] = Field(default_factory=list)
    url: Optional[str] = None


class ResumeParseResponse(BaseModel):
    full_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    summary: Optional[str] = None
    skills: List[str] = Field(default_factory=list)
    experience: List[ExperienceEntry] = Field(default_factory=list)
    education: List[EducationEntry] = Field(default_factory=list)
    projects: List[ProjectEntry] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    raw_text: str = ""


class JobParseRequest(BaseModel):
    text: str = Field(..., min_length=50, description="Raw job description text")
    title: Optional[str] = None
    company: Optional[str] = None


class JobParseResponse(BaseModel):
    job_title: Optional[str] = None
    required_skills: List[str] = Field(default_factory=list)
    preferred_skills: List[str] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    experience_level: Optional[str] = None
    experience_years: Optional[int] = None
    education_requirements: List[str] = Field(default_factory=list)
    employment_type: Optional[str] = None
