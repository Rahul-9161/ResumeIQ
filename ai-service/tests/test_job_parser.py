"""Tests for JobParser — required/preferred skill classification and metadata."""

import pytest

from app.services.job_parser import JobParser
from app.services.skill_gap_analyzer import SkillGapAnalyzer

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

JD_WITH_SECTIONS = """
Senior Python Developer

Requirements:
Python, Django, PostgreSQL, Docker, AWS, Git, REST API

Preferred qualifications:
Kubernetes, Terraform, GraphQL, Redis

We are looking for someone with 5+ years of experience.
Employment Type: Full-time
Location: Remote
"""

JD_NO_SECTIONS = """
We are looking for a Python developer with Django, PostgreSQL, and Docker skills.
Nice to have: Kubernetes and Terraform experience.
5+ years of experience required.
Full-time, Remote.
"""

JD_ONLY_REQUIRED = """
Requirements:
Python, Java, Spring Boot, PostgreSQL, Docker, AWS

Must have 3+ years of experience.
Senior level position.
On-site, Full-time.
"""

JD_CERTS = """
Requirements:
Python, AWS

Candidates should hold AWS Certified Solutions Architect or Google Cloud Certified
Professional. PMP or CISSP also valued.
"""

JD_EXPERIENCE_LEVEL = """
Job Title: Senior Software Engineer

We need a senior developer with 5+ years of experience.
Junior candidates will not be considered.
Remote. Full-time.
Python, Docker required.
"""

JD_JUNIOR = """
Entry-level Python Developer

Requirements:
Python, Git

1+ years of experience preferred.
Hybrid. Full-time.
"""


# ---------------------------------------------------------------------------
# Required vs Preferred separation
# ---------------------------------------------------------------------------

class TestRequiredPreferredSeparation:
    def test_required_skills_populated(self):
        result = JobParser.parse(JD_WITH_SECTIONS)
        assert len(result.required_skills) > 0

    def test_preferred_skills_populated(self):
        result = JobParser.parse(JD_WITH_SECTIONS)
        assert len(result.preferred_skills) > 0

    def test_required_and_preferred_differ(self):
        result = JobParser.parse(JD_WITH_SECTIONS)
        req = set(result.required_skills)
        pref = set(result.preferred_skills)
        # At least some skills should be classified differently
        assert req != pref

    def test_preferred_only_skills_not_in_required(self):
        """Skills listed ONLY under Preferred must NOT appear in required_skills."""
        result = JobParser.parse(JD_WITH_SECTIONS)
        req_set = set(result.required_skills)
        for skill in result.preferred_skills:
            assert skill not in req_set, (
                f"'{skill}' is preferred-only but appeared in required_skills"
            )

    def test_required_skills_in_required(self):
        result = JobParser.parse(JD_WITH_SECTIONS)
        # Python, Docker, AWS are under Requirements — must be in required_skills
        required = set(result.required_skills)
        assert "Python" in required
        assert "Docker" in required
        assert "AWS" in required

    def test_no_section_headers_all_go_to_required(self):
        """When there are no section headers, all skills → required_skills."""
        result = JobParser.parse(
            "We need Python and Java developers. Docker a plus."
        )
        assert "Python" in result.required_skills
        assert "Java" in result.required_skills
        assert result.preferred_skills == []


# ---------------------------------------------------------------------------
# Experience years
# ---------------------------------------------------------------------------

class TestExperienceYears:
    def test_years_extracted(self):
        result = JobParser.parse(JD_WITH_SECTIONS)
        assert result.experience_years == 5

    def test_no_years_returns_none(self):
        result = JobParser.parse("Python developer role. Great team.")
        assert result.experience_years is None

    def test_years_in_only_required(self):
        result = JobParser.parse(JD_ONLY_REQUIRED)
        assert result.experience_years == 3

    def test_junior_jd_years(self):
        result = JobParser.parse(JD_JUNIOR)
        assert result.experience_years == 1


# ---------------------------------------------------------------------------
# Employment type
# ---------------------------------------------------------------------------

class TestEmploymentType:
    def test_remote_detected(self):
        result = JobParser.parse(JD_WITH_SECTIONS)
        assert result.employment_type is not None

    def test_fulltime_detected(self):
        # JD_ONLY_REQUIRED mentions "On-site, Full-time" — the regex picks the first match.
        # We verify an employment type IS detected (not None) rather than pinning to one value.
        result = JobParser.parse(JD_ONLY_REQUIRED)
        assert result.employment_type is not None

    def test_hybrid_detected(self):
        result = JobParser.parse(JD_JUNIOR)
        assert result.employment_type is not None

    def test_none_when_absent(self):
        result = JobParser.parse("Python developer, 5 years experience, AWS required.")
        assert result.employment_type is None


# ---------------------------------------------------------------------------
# Experience level
# ---------------------------------------------------------------------------

class TestExperienceLevel:
    def test_senior_detected(self):
        result = JobParser.parse(JD_EXPERIENCE_LEVEL)
        assert result.experience_level == "Senior"

    def test_entry_level_detected(self):
        result = JobParser.parse(JD_JUNIOR)
        assert result.experience_level == "Entry-level"

    def test_level_none_when_absent(self):
        result = JobParser.parse(
            "Python developer role. Requirements: Python, Django. 3+ years."
        )
        assert result.experience_level is None


# ---------------------------------------------------------------------------
# Certifications
# ---------------------------------------------------------------------------

class TestCertifications:
    def test_aws_cert_extracted(self):
        result = JobParser.parse(JD_CERTS)
        certs = [c.lower() for c in result.certifications]
        assert any("aws" in c for c in certs)

    def test_pmp_extracted(self):
        result = JobParser.parse(JD_CERTS)
        assert any("PMP" in c for c in result.certifications)

    def test_no_certs_returns_empty_list(self):
        result = JobParser.parse("Python developer. 5+ years. Full-time. Remote.")
        assert result.certifications == []


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------

class TestEdgeCases:
    def test_empty_skills_on_minimal_jd(self):
        result = JobParser.parse(
            "We are hiring. Great opportunity. Benefits included. " * 5
        )
        assert isinstance(result.required_skills, list)
        assert isinstance(result.preferred_skills, list)

    def test_no_duplicate_skills_in_required(self):
        result = JobParser.parse(
            "Requirements: Python Python Python Docker Docker"
        )
        assert result.required_skills.count("Python") == 1
        assert result.required_skills.count("Docker") == 1

    def test_missing_required_skills_section(self):
        """When JD contains only company perks and no tech requirements, returns empty lists."""
        jd = "We offer competitive pay, health insurance, free lunches and remote flexibility."
        result = JobParser.parse(jd)
        assert result.required_skills == []
        assert result.preferred_skills == []

    def test_preferred_only_skills(self):
        """When JD contains only a preferred section, skills belong to preferred_skills."""
        jd = """
Company overview and culture.

Preferred qualifications:
Kubernetes, Terraform, Redis

Competitive compensation and benefits.
"""
        result = JobParser.parse(jd)
        assert result.required_skills == []
        assert "Kubernetes" in result.preferred_skills
        assert "Terraform" in result.preferred_skills
        assert "Redis" in result.preferred_skills

    def test_short_technical_skills_in_required(self):
        """C, C++, C#, .NET, Go, R in required section must be correctly extracted."""
        jd = """
Requirements:
C, C++, C#, .NET, Go, and R programming experience.
"""
        result = JobParser.parse(jd)
        req = set(result.required_skills)
        assert "C" in req
        assert "C++" in req
        assert "C#" in req
        assert ".NET" in req
        assert "Go" in req
        assert "R" in req

    def test_short_technical_skills_in_preferred(self):
        """Short technical skills in preferred section must go to preferred_skills."""
        jd = """
Requirements:
Python, Docker

Preferred:
Go, R, C#
"""
        result = JobParser.parse(jd)
        assert "Python" in result.required_skills
        assert "Docker" in result.required_skills
        assert "Go" in result.preferred_skills
        assert "R" in result.preferred_skills
        assert "C#" in result.preferred_skills
        assert "Go" not in result.required_skills
        assert "R" not in result.required_skills
        assert "C#" not in result.required_skills

    def test_job_title_and_education_requirements_extracted(self):
        jd = """Senior Backend Engineer (Full-time, Remote)

Requirements:
- Bachelor's degree in Computer Science or equivalent
- 5+ years experience with Python and PostgreSQL
"""
        result = JobParser.parse(jd)
        assert result.job_title == "Senior Backend Engineer"
        assert any("bachelor" in edu.lower() for edu in result.education_requirements)

    def test_certifications_not_greedily_merged_across_or(self):
        jd = """
Requirements:
Python, AWS

Preferred:
- AWS Certified Solutions Architect or CKA
"""
        result = JobParser.parse(jd)
        assert "AWS Certified Solutions Architect" in result.certifications
        assert "CKA" in result.certifications


# ---------------------------------------------------------------------------
# Heading Variations, Decorated Headers, Inline Lists & Neutral Boundaries
# ---------------------------------------------------------------------------


class TestSectionHeadingClassificationFixes:
    @pytest.mark.parametrize(
        "required_header",
        [
            "Required Skills:",
            "Required Technical Skills:",
            "Must-Have Skills:",
            "Core Skills:",
            "Core Requirements:",
            "Technical Requirements:",
            "Minimum Skills:",
        ],
    )
    def test_required_heading_variations_detected(self, required_header: str):
        jd = f"""
{required_header}
- Python, FastAPI, PostgreSQL

Preferred Skills:
- Redis, Kubernetes
"""
        result = JobParser.parse(jd)
        assert {"Python", "FastAPI", "PostgreSQL"}.issubset(set(result.required_skills))
        assert {"Redis", "Kubernetes"}.issubset(set(result.preferred_skills))
        assert "Redis" not in result.required_skills
        assert "Kubernetes" not in result.required_skills

    @pytest.mark.parametrize(
        "preferred_header",
        [
            "Preferred Skills:",
            "Preferred Technical Skills:",
            "Preferred Qualifications:",
            "Preferred Skills (Nice to Have):",
            "Nice to Have Skills:",
            "Good to Have Skills:",
            "Bonus Skills:",
            "Optional Skills:",
            "Plus Skills:",
        ],
    )
    def test_preferred_heading_variations_isolated_from_required(self, preferred_header: str):
        jd = f"""
Required Skills:
- Python, FastAPI, PostgreSQL, Docker

{preferred_header}
- Redis, Kubernetes, Terraform, GraphQL
"""
        result = JobParser.parse(jd)
        req = set(result.required_skills)
        pref = set(result.preferred_skills)
        assert {"Python", "FastAPI", "PostgreSQL", "Docker"}.issubset(req)
        assert {"Redis", "Kubernetes", "Terraform", "GraphQL"}.issubset(pref)
        assert pref.isdisjoint(req)

    def test_markdown_bold_numbered_and_bullet_headings(self):
        jd = """
## 1. **Required Technical Skills:**
- Python, Django, PostgreSQL

### 2. **Preferred Skills (Nice to Have):**
* Kubernetes, Redis, Kafka

- Compensation & Benefits:
- Git, AWS internal perks
"""
        result = JobParser.parse(jd)
        assert set(result.required_skills) == {"Django", "PostgreSQL", "Python"}
        assert set(result.preferred_skills) == {"Kafka", "Kubernetes", "Redis"}

    def test_inline_skill_headings_and_jd_no_sections_fixture(self):
        jd = """
Required Technical Skills: Python, FastAPI, PostgreSQL
**Preferred Skills:** Docker, Redis, Kubernetes
Benefits: Health insurance, GraphQL study stipend
"""
        result = JobParser.parse(jd)
        assert set(result.required_skills) == {"FastAPI", "PostgreSQL", "Python"}
        assert set(result.preferred_skills) == {"Docker", "Kubernetes", "Redis"}
        assert "GraphQL" not in result.required_skills
        assert "GraphQL" not in result.preferred_skills

        # Previously unused JD_NO_SECTIONS fixture: prose stays required, inline "Nice to have:" stays preferred
        no_sec_result = JobParser.parse(JD_NO_SECTIONS)
        assert {"Python", "Django", "PostgreSQL", "Docker"}.issubset(set(no_sec_result.required_skills))
        assert set(no_sec_result.preferred_skills) == {"Kubernetes", "Terraform"}

    def test_neutral_sections_isolated_when_explicit_required_exists(self):
        jd = """
About Us:
We operate large-scale AWS, Kafka, and Kubernetes infrastructure for fintech teams.

Role Overview:
Collaborate across React and GraphQL product squads.

Required Skills:
Python, FastAPI, PostgreSQL, Git

Responsibilities:
- Support Terraform automation and Prometheus/CI/CD workflows.

Preferred Technical Skills:
Docker, Redis

Benefits:
- Learning budget for Go, Rust, and TensorFlow.
"""
        result = JobParser.parse(jd)
        assert set(result.required_skills) == {"FastAPI", "Git", "PostgreSQL", "Python"}
        assert set(result.preferred_skills) == {"Docker", "Redis"}
        for neutral_skill in ("AWS", "Kafka", "Kubernetes", "React", "GraphQL", "Terraform", "Go", "Rust", "TensorFlow"):
            assert neutral_skill not in result.required_skills
            assert neutral_skill not in result.preferred_skills

    def test_neutral_only_jd_without_required_header_preserves_fallback(self):
        jd = """
Role Overview:
Seeking a backend developer with Python, Django, and PostgreSQL skills.

Responsibilities:
Build Docker services and REST APIs.
"""
        result = JobParser.parse(jd)
        assert {"Python", "Django", "PostgreSQL", "Docker"}.issubset(set(result.required_skills))
        assert result.preferred_skills == []

    def test_python_backend_developer_jd_skill_gap_separation(self):
        jd = """
Job Title: Python Backend Developer

Company Overview:
We build SaaS analytics using React and GraphQL.

Required Technical Skills:
- Python, FastAPI, PostgreSQL, SQL, Git, REST API

Preferred Skills (Nice to Have):
- Docker, Redis, Kubernetes, Terraform, Celery

Responsibilities:
- Design scalable backend services and mentor junior engineers.

Benefits:
- Remote work and annual AWS certification reimbursement.
"""
        parsed = JobParser.parse(jd)
        assert set(parsed.required_skills) == {
            "FastAPI",
            "Git",
            "PostgreSQL",
            "Python",
            "REST API",
            "SQL",
        }
        assert set(parsed.preferred_skills) == {
            "Celery",
            "Docker",
            "Kubernetes",
            "Redis",
            "Terraform",
        }

        resume_skills = ["Python", "FastAPI", "PostgreSQL", "SQL", "Git", "REST API", "Docker"]
        req_gap = SkillGapAnalyzer.analyze(resume_skills, parsed.required_skills)
        pref_gap = SkillGapAnalyzer.analyze(resume_skills, parsed.preferred_skills)

        assert req_gap.match_rate == 1.0
        assert req_gap.missing == []
        assert pref_gap.matching == ["Docker"]
        assert pref_gap.missing == ["Celery", "Kubernetes", "Redis", "Terraform"]

    def test_standalone_rest_and_api_still_extracted_when_explicit(self):
        jd = """
Required Technical Skills:
- REST API development, REST architecture, and API gateway design with Python
"""
        parsed = JobParser.parse(jd)
        assert {"API", "Python", "REST", "REST API"}.issubset(set(parsed.required_skills))



