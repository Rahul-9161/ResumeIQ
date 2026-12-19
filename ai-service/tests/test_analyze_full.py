"""
Integration tests for POST /api/v1/analyze/full and backward compatibility of POST /api/v1/analyze/.
"""

import io
import sys
import types
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from unittest.mock import MagicMock, patch

from pydantic import BaseModel

# ---------------------------------------------------------------------------
# Module stubs — must be inserted BEFORE any app import
# ---------------------------------------------------------------------------

def _make_module(name: str, **attrs):
    m = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(m, k, v)
    sys.modules[name] = m
    return m


_make_module("sentence_transformers", SentenceTransformer=MagicMock)
_make_module("pydantic_settings", BaseSettings=BaseModel, SettingsConfigDict=dict)
_make_module("pdfplumber", open=MagicMock())
_make_module("PyPDF2", PdfReader=MagicMock())

_sklearn_metrics = _make_module("sklearn.metrics")
_sklearn_metrics_pairwise = _make_module("sklearn.metrics.pairwise")
_sklearn_metrics_pairwise.cosine_similarity = MagicMock(return_value=[[0.84]])
_make_module("sklearn", metrics=_sklearn_metrics)

from fastapi import status
from fastapi.testclient import TestClient

from app.config import settings
from app.core.security import verify_api_key
from app.main import app

app.dependency_overrides[verify_api_key] = lambda: "test-key"
client = TestClient(app, raise_server_exceptions=False)
HEADERS = {"X-API-Key": "test-key"}

SAMPLE_RESUME_TEXT = """Alex Mercer
alex.mercer@example.com
+1 (415) 890-1234

PROFESSIONAL SUMMARY
Senior Backend Engineer with 6+ years of experience building distributed APIs and ML data pipelines using Python, Go, FastAPI, and PostgreSQL.

EXPERIENCE
Senior Software Engineer | CloudScale Inc | Mar 2021 - Present
  - Architected microservices in Python, FastAPI, and Go handling 50k RPS
  - Managed PostgreSQL with pgvector and Redis clusters on AWS EKS

Software Engineer | DataForge | Jun 2018 - Feb 2021
  - Built ETL pipelines with Python, Docker, and Kafka

EDUCATION
B.S. Computer Science
University of California, Berkeley
2018

SKILLS
Python, Go, FastAPI, PostgreSQL, pgvector, Redis, Docker, Kubernetes, AWS, Git

PROJECTS
ResumeIQ Engine
  Open-source resume intelligence tool using FastAPI and Docker
  https://github.com/amercer/resumeiq

CERTIFICATIONS
AWS Certified Solutions Architect
"""

SAMPLE_JOB_DESCRIPTION = """Senior Backend Engineer (Full-time, Remote)

About the Role
We are seeking a Senior Backend Engineer with a Bachelor's degree in Computer Science and 5+ years of experience building scalable cloud services.

Requirements:
- 5+ years experience with Python, FastAPI, PostgreSQL, Docker, AWS, and REST API
- Production experience with microservices and CI/CD

Preferred Qualifications:
- Experience with Go, Kubernetes, Terraform, and Kafka
- AWS Certified Solutions Architect or CKA
"""


def _make_pdf_bytes() -> bytes:
    return b"%PDF-1.4 sample binary payload"


def _make_docx_bytes(lines: list[str]) -> bytes:
    ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    paragraphs = "".join(f"<w:p><w:r><w:t>{line}</w:t></w:r></w:p>" for line in lines)
    xml = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<w:document xmlns:w="{ns}"><w:body>{paragraphs}</w:body></w:document>'
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("[Content_Types].xml", "<Types/>")
        zf.writestr("word/document.xml", xml)
    return buf.getvalue()


class TestExistingAnalyzeBackwardCompatibility:
    def test_legacy_analyze_endpoint_schema_unchanged(self):
        payload = {
            "resume_text": SAMPLE_RESUME_TEXT,
            "job_text": SAMPLE_JOB_DESCRIPTION,
            "resume_skills": ["AWS", "Docker", "FastAPI", "PostgreSQL", "Python"],
            "job_required_skills": ["AWS", "CI/CD", "Docker", "PostgreSQL", "Python"],
        }
        with patch("app.services.semantic_matcher.SemanticMatcher.similarity", return_value=0.80):
            resp = client.post("/api/v1/analyze/", headers=HEADERS, json=payload)

        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()
        assert set(data.keys()) == {
            "overall_score",
            "ats_score",
            "semantic_score",
            "skill_gap",
            "recommendations",
        }
        assert 0 <= data["overall_score"] <= 100
        assert data["semantic_score"] == 80.0
        assert data["skill_gap"]["missing"] == ["CI/CD"]
        assert data["skill_gap"]["match_rate"] == 0.8


class TestAnalyzeFullWorkflow:
    def test_pdf_upload_full_analysis_returns_complete_payload(self):
        with (
            patch("app.services.document_extractor.PdfExtractor.extract", return_value=SAMPLE_RESUME_TEXT),
            patch("app.services.semantic_matcher.SemanticMatcher.similarity", return_value=0.84),
        ):
            resp = client.post(
                "/api/v1/analyze/full",
                headers=HEADERS,
                files={"file": ("alex_mercer.pdf", _make_pdf_bytes(), "application/pdf")},
                data={"job_description": SAMPLE_JOB_DESCRIPTION},
            )

        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()

        # 1. Scores
        assert 0 <= data["overall_score"] <= 100
        assert data["semantic_score"] == 84.0
        assert 0 <= data["ats_score"]["total"] <= 100
        assert 0 <= data["ats_score"]["keyword_match"] <= 100
        assert 0 <= data["ats_score"]["format_score"] <= 100
        assert 0 <= data["ats_score"]["section_score"] <= 100

        # 2. Skill gap (required)
        assert "Python" in data["skill_gap"]["matching"]
        assert "CI/CD" in data["skill_gap"]["missing"]

        # 3. Preferred skills breakdown
        pref = data["preferred_skills"]
        assert "Go" in pref["preferred_skills"]
        assert "Go" in pref["matching"]
        assert "Kubernetes" in pref["matching"]
        assert "Terraform" in pref["missing"]

        # 4. Extracted resume details
        resume = data["resume"]
        assert resume["full_name"] == "Alex Mercer"
        assert resume["email"] == "alex.mercer@example.com"
        assert resume["education"][0]["year"] == "2018"
        assert resume["experience"][0]["company"] == "CloudScale Inc"
        assert "AWS Certified Solutions Architect" in resume["certifications"]
        assert len(resume["projects"]) == 1

        # 5. Parsed job metadata
        job = data["job"]
        assert job["job_title"] == "Senior Backend Engineer"
        assert job["experience_years"] == 5
        assert job["experience_level"] == "Senior"
        assert job["employment_type"] == "Full-time"
        assert len(job["education_requirements"]) >= 1
        assert "AWS Certified Solutions Architect" in job["certifications"]
        assert "CKA" in job["certifications"]

        # 6. Grounded recommendations
        assert len(data["recommendations"]) >= 1
        joined = " ".join(data["recommendations"])
        assert "CI/CD" in joined or "Terraform" in joined

    def test_docx_upload_full_analysis_end_to_end(self):
        """Uses real DocxExtractor without mocking DOCX extraction."""
        docx_bytes = _make_docx_bytes(SAMPLE_RESUME_TEXT.splitlines())
        with patch("app.services.semantic_matcher.SemanticMatcher.similarity", return_value=0.79):
            resp = client.post(
                "/api/v1/analyze/full",
                headers=HEADERS,
                files={
                    "file": (
                        "alex_mercer.docx",
                        docx_bytes,
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    )
                },
                data={
                    "job_description": SAMPLE_JOB_DESCRIPTION,
                    "job_title": "Principal Platform Engineer",
                },
            )

        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()
        assert data["resume"]["full_name"] == "Alex Mercer"
        assert data["resume"]["education"][0]["year"] == "2018"
        assert data["job"]["job_title"] == "Principal Platform Engineer"
        assert data["semantic_score"] == 79.0
        assert "Python" in data["skill_gap"]["matching"]

    def test_concurrent_full_analysis_requests(self):
        docx_bytes = _make_docx_bytes(SAMPLE_RESUME_TEXT.splitlines())

        with patch("app.services.semantic_matcher.SemanticMatcher.similarity", return_value=0.81):
            def _call(_: int) -> int:
                return client.post(
                    "/api/v1/analyze/full",
                    headers=HEADERS,
                    files={
                        "file": (
                            "resume.docx",
                            docx_bytes,
                            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        )
                    },
                    data={"job_description": SAMPLE_JOB_DESCRIPTION},
                ).status_code

            with ThreadPoolExecutor(max_workers=6) as pool:
                statuses = [f.result() for f in as_completed([pool.submit(_call, i) for i in range(6)])]

        assert all(s == status.HTTP_200_OK for s in statuses), statuses


class TestAnalyzeFullErrorHandling:
    def test_empty_job_description_rejected_422(self):
        resp = client.post(
            "/api/v1/analyze/full",
            headers=HEADERS,
            files={"file": ("resume.pdf", _make_pdf_bytes(), "application/pdf")},
            data={"job_description": "    "},
        )
        assert resp.status_code == 422

    def test_short_job_description_rejected_422(self):
        resp = client.post(
            "/api/v1/analyze/full",
            headers=HEADERS,
            files={"file": ("resume.pdf", _make_pdf_bytes(), "application/pdf")},
            data={"job_description": "Too short JD"},
        )
        assert resp.status_code == 422

    def test_unsupported_file_format_rejected_415(self):
        resp = client.post(
            "/api/v1/analyze/full",
            headers=HEADERS,
            files={"file": ("resume.txt", b"Plain text resume", "text/plain")},
            data={"job_description": SAMPLE_JOB_DESCRIPTION},
        )
        assert resp.status_code == status.HTTP_415_UNSUPPORTED_MEDIA_TYPE

    def test_plain_zip_disguised_as_docx_rejected_415(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("readme.txt", "not a docx")
        resp = client.post(
            "/api/v1/analyze/full",
            headers=HEADERS,
            files={"file": ("fake.docx", buf.getvalue(), "application/octet-stream")},
            data={"job_description": SAMPLE_JOB_DESCRIPTION},
        )
        assert resp.status_code == status.HTTP_415_UNSUPPORTED_MEDIA_TYPE

    def test_oversized_file_rejected_413(self):
        limit = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
        oversized = b"%PDF-1.4 " + b"A" * (limit + 1)
        resp = client.post(
            "/api/v1/analyze/full",
            headers=HEADERS,
            files={"file": ("big.pdf", oversized, "application/pdf")},
            data={"job_description": SAMPLE_JOB_DESCRIPTION},
        )
        assert resp.status_code == 413

    def test_unextractable_pdf_returns_422(self):
        with patch("app.services.document_extractor.PdfExtractor.extract", return_value=""):
            resp = client.post(
                "/api/v1/analyze/full",
                headers=HEADERS,
                files={"file": ("scan.pdf", _make_pdf_bytes(), "application/pdf")},
                data={"job_description": SAMPLE_JOB_DESCRIPTION},
            )
        assert resp.status_code == 422

    def test_corrupted_docx_returns_422(self):
        # Empty DOCX paragraphs -> empty extracted text -> 422
        empty_docx = _make_docx_bytes([])
        resp = client.post(
            "/api/v1/analyze/full",
            headers=HEADERS,
            files={
                "file": (
                    "empty.docx",
                    empty_docx,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
            data={"job_description": SAMPLE_JOB_DESCRIPTION},
        )
        assert resp.status_code == 422

    def test_missing_api_key_rejected_401(self):
        saved = app.dependency_overrides.pop(verify_api_key, None)
        try:
            resp = client.post(
                "/api/v1/analyze/full",
                files={"file": ("resume.pdf", _make_pdf_bytes(), "application/pdf")},
                data={"job_description": SAMPLE_JOB_DESCRIPTION},
            )
            assert resp.status_code == status.HTTP_401_UNAUTHORIZED
        finally:
            if saved:
                app.dependency_overrides[verify_api_key] = saved

    def test_misleading_pdf_extension_with_docx_bytes_rejected_415(self):
        docx_bytes = _make_docx_bytes(SAMPLE_RESUME_TEXT.splitlines())
        resp = client.post(
            "/api/v1/analyze/full",
            headers=HEADERS,
            files={"file": ("disguised.pdf", docx_bytes, "application/pdf")},
            data={"job_description": SAMPLE_JOB_DESCRIPTION},
        )
        assert resp.status_code == status.HTTP_415_UNSUPPORTED_MEDIA_TYPE

    def test_misleading_docx_extension_with_pdf_bytes_rejected_415(self):
        resp = client.post(
            "/api/v1/analyze/full",
            headers=HEADERS,
            files={
                "file": (
                    "disguised.docx",
                    _make_pdf_bytes(),
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
            data={"job_description": SAMPLE_JOB_DESCRIPTION},
        )
        assert resp.status_code == status.HTTP_415_UNSUPPORTED_MEDIA_TYPE

    def test_empty_file_rejected_400(self):
        resp = client.post(
            "/api/v1/analyze/full",
            headers=HEADERS,
            files={"file": ("empty.pdf", b"", "application/pdf")},
            data={"job_description": SAMPLE_JOB_DESCRIPTION},
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST


class TestPhase3PreferredAdditionalSeparationAndIntegration:
    def test_preferred_skills_excluded_from_additional_resume_skills(self):
        with (
            patch("app.services.document_extractor.PdfExtractor.extract", return_value=SAMPLE_RESUME_TEXT),
            patch("app.services.semantic_matcher.SemanticMatcher.similarity", return_value=0.84),
        ):
            resp = client.post(
                "/api/v1/analyze/full",
                headers=HEADERS,
                files={"file": ("alex_mercer.pdf", _make_pdf_bytes(), "application/pdf")},
                data={"job_description": SAMPLE_JOB_DESCRIPTION},
            )

        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()
        req_matching = set(data["skill_gap"]["matching"])
        pref_skills = set(data["preferred_skills"]["preferred_skills"])
        pref_matching = set(data["preferred_skills"]["matching"])
        additional = set(data["skill_gap"]["additional"])

        assert "Go" in pref_matching
        assert "Kubernetes" in pref_matching
        assert additional.isdisjoint(req_matching)
        assert additional.isdisjoint(pref_skills)
        assert additional.isdisjoint(pref_matching)

    def test_aarav_sharma_backend_pipeline_consistency(self):
        aarav_resume = """AARAV SHARMA
PYTHON BACKEND DEVELOPER | MACHINE LEARNING ENTHUSIAST
Lucknow, India | aarav.sharma@example.com | +91-9000000000
PROFESSIONAL SUMMARY
Motivated Computer Science graduate with hands-on experience in Python development, REST API development, database management, and machine learning. Skilled in building backend applications using Python, FastAPI, Flask, and SQL.
TECHNICAL SKILLS
Programming: Python, Java, SQL
Backend: FastAPI, Flask, REST APIs
Databases: MySQL, PostgreSQL, MongoDB
Machine Learning: Scikit-learn, Pandas, NumPy
Tools: Git, GitHub, Docker, Linux
PROJECTS
Fraud Detection System
• Developed a machine learning model using Python, Pandas, NumPy, and Scikit-learn.
• Built a REST API using FastAPI to serve predictions.
Student Management System
• Developed a backend application using Python and Flask with MySQL.
• Used Git and GitHub for version control.
Resume Analyzer
• Built a resume analysis application using Python and NLP techniques.
EDUCATION
Bachelor of Technology (B.Tech), Computer Science and Engineering
ABC Institute of Technology | 2022–2026
CERTIFICATIONS
Python Programming | Machine Learning Fundamentals | SQL for Beginners
"""
        python_backend_jd = """Job Title: Python Backend Developer

Required Technical Skills:
- Python, FastAPI, PostgreSQL, SQL, Git, REST API

Preferred Skills:
- Docker, Linux, MongoDB, Redis, Kubernetes, CI/CD

Responsibilities:
- Build scalable microservices and database pipelines.
"""
        with (
            patch("app.services.document_extractor.PdfExtractor.extract", return_value=aarav_resume),
            patch("app.services.semantic_matcher.SemanticMatcher.similarity", return_value=0.645),
        ):
            resp = client.post(
                "/api/v1/analyze/full",
                headers=HEADERS,
                files={"file": ("aarav.pdf", _make_pdf_bytes(), "application/pdf")},
                data={"job_description": python_backend_jd},
            )

        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()

        # Required skills matched without compound "REST" / "API" inflation
        assert data["skill_gap"]["match_rate"] == 1.0
        assert set(data["skill_gap"]["matching"]) == {
            "FastAPI",
            "Git",
            "PostgreSQL",
            "Python",
            "REST API",
            "SQL",
        }
        assert data["skill_gap"]["missing"] == []

        # Matched preferred skills do NOT leak into additional resume skills
        assert set(data["preferred_skills"]["matching"]) == {"Docker", "Linux", "MongoDB"}
        assert set(data["preferred_skills"]["missing"]) == {"CI/CD", "Kubernetes", "Redis"}
        additional = set(data["skill_gap"]["additional"])
        assert additional.isdisjoint({"Docker", "Linux", "MongoDB"})
        assert {"Flask", "GitHub", "Java", "MySQL", "NLP"}.issubset(additional)

        # Overall score matches exact documented formula (50% ATS + 30% semantic + 20% skill_gap)
        expected_overall = min(
            round(
                data["ats_score"]["total"] * 0.5
                + 64.5 * 0.3
                + data["skill_gap"]["match_rate"] * 100 * 0.2
            ),
            100,
        )
        assert data["semantic_score"] == 64.5
        assert data["overall_score"] == expected_overall

        # Phase 4 fresher-aware evaluation + recommendation quality assertions:
        # 1. Section score does not penalize Aarav's fresher profile for missing Experience/Objective
        assert data["ats_score"]["section_score"] == 100
        joined_recs = " ".join(data["recommendations"])
        assert "Objective" not in joined_recs
        # 2. Generic prose words never appear in keyword recommendations
        for filler in ("enthusiastic", "develop", "maintain", "integrate"):
            assert filler not in joined_recs.lower()

        # Experienced JD mentioning incidental intern mentoring evaluates Experience properly
        senior_jd = (
            "Job Title: Senior Python Engineer\n"
            "Required Technical Skills:\n"
            "- Senior Engineer with 5+ years experience; mentor a summer intern.\n"
            "- Python, FastAPI, PostgreSQL, SQL, Git, Grafana, Prometheus\n"
        )
        with (
            patch("app.services.document_extractor.PdfExtractor.extract", return_value=aarav_resume),
            patch("app.services.semantic_matcher.SemanticMatcher.similarity", return_value=0.645),
        ):
            resp_sr = client.post(
                "/api/v1/analyze/full",
                headers=HEADERS,
                files={"file": ("aarav.pdf", _make_pdf_bytes(), "application/pdf")},
                data={"job_description": senior_jd},
            )
        assert resp_sr.status_code == status.HTTP_200_OK
        sr_data = resp_sr.json()
        assert sr_data["ats_score"]["section_score"] == 80
        sr_recs = " ".join(sr_data["recommendations"])
        assert "Experience" in sr_recs
        assert "Objective" not in sr_recs
        assert "Grafana" in sr_recs or "Prometheus" in sr_recs
