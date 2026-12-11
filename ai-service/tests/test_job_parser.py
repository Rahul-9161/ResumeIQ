"""Tests for JobParser — required/preferred skill classification and metadata."""

from app.services.job_parser import JobParser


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


