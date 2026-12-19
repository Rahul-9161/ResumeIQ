"""Tests for ResumeParser — section extraction and no-fabrication guarantee."""

from unittest.mock import patch

from app.services.ats_scorer import AtsScorer
from app.services.pdf_extractor import PdfExtractor
from app.services.resume_parser import ResumeParser

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

EMPTY_RESUME = ""
EMAIL_ONLY = "john.doe@example.com"
PHONE_ONLY = "+1 (555) 123-4567"

FULL_RESUME = """John Smith
john.smith@example.com
+1-555-987-6543

SUMMARY
Experienced software engineer with 7 years building scalable backend systems.

EXPERIENCE
Senior Software Engineer | Acme Corp | Jan 2021 - Present
  • Designed microservices architecture using Spring Boot and Docker
  • Led migration to Kubernetes on AWS EKS

Software Engineer | Beta Inc | Jun 2018 - Dec 2020
  • Built REST APIs with Python and FastAPI
  • Maintained PostgreSQL databases

EDUCATION
B.S. Computer Science
State University
2018

SKILLS
Python, Java, Spring Boot, Docker, Kubernetes, AWS, PostgreSQL, REST

PROJECTS
ResumeIQ Platform
  An AI-powered resume analysis tool built with FastAPI and Python
  https://github.com/jsmith/resumeiq

Personal Portfolio
  A React and TypeScript personal portfolio site
"""

RESUME_NO_SECTIONS = """
Alice Johnson
alice@example.com
Worked with Python and Java for 5 years on various backend projects.
"""

RESUME_MISSING_PROJECTS = """
Bob Lee
bob@email.com

SUMMARY
Backend developer with expertise in Java.

EXPERIENCE
Engineer | Corp | 2020 - 2023
  • Developed APIs

EDUCATION
B.Tech Computer Science
Tech University
2020

SKILLS
Java, Spring Boot, PostgreSQL
"""


# ---------------------------------------------------------------------------
# Empty / minimal inputs
# ---------------------------------------------------------------------------

class TestEmptyAndMinimal:
    def test_empty_string_returns_response(self):
        result = ResumeParser.parse(EMPTY_RESUME)
        assert result is not None

    def test_empty_string_all_none_or_empty(self):
        result = ResumeParser.parse(EMPTY_RESUME)
        assert result.full_name is None
        assert result.email is None
        assert result.phone is None
        assert result.summary is None
        assert result.skills == []
        assert result.experience == []
        assert result.education == []
        assert result.projects == []

    def test_email_only_extracts_email(self):
        result = ResumeParser.parse(EMAIL_ONLY)
        assert result.email == "john.doe@example.com"
        assert result.full_name is None
        assert result.skills == []
        assert result.experience == []

    def test_phone_only_extracts_phone(self):
        result = ResumeParser.parse(PHONE_ONLY)
        assert result.phone is not None
        assert result.full_name is None


# ---------------------------------------------------------------------------
# Full resume with all sections
# ---------------------------------------------------------------------------

class TestFullResume:
    def setup_method(self):
        self.result = ResumeParser.parse(FULL_RESUME)

    def test_full_name_extracted(self):
        assert self.result.full_name == "John Smith"

    def test_email_extracted(self):
        assert self.result.email == "john.smith@example.com"

    def test_phone_extracted(self):
        assert self.result.phone is not None

    def test_summary_extracted(self):
        assert self.result.summary is not None
        assert "software engineer" in self.result.summary.lower()

    def test_summary_not_fabricated(self):
        """Summary must only contain text that was in the resume."""
        assert "7 years" in self.result.summary

    def test_skills_use_canonical_casing(self):
        skills = self.result.skills
        # Should NOT be lowercase raw values
        assert "Python" in skills
        assert "Docker" in skills
        assert "AWS" in skills
        assert "PostgreSQL" in skills

    def test_experience_non_empty(self):
        assert len(self.result.experience) >= 1

    def test_experience_first_entry_has_title(self):
        assert self.result.experience[0].title is not None

    def test_education_non_empty(self):
        assert len(self.result.education) >= 1

    def test_education_has_degree(self):
        edu = self.result.education[0]
        assert edu.degree is not None
        assert "B.S" in edu.degree or "Bachelor" in edu.degree or "B.S." in edu.degree

    def test_projects_non_empty(self):
        assert len(self.result.projects) >= 1

    def test_projects_first_has_name(self):
        assert self.result.projects[0].name is not None

    def test_raw_text_preserved(self):
        assert self.result.raw_text == FULL_RESUME


# ---------------------------------------------------------------------------
# Missing sections — graceful degradation, no fabrication
# ---------------------------------------------------------------------------

class TestMissingSections:
    def test_no_projects_section_returns_empty_list(self):
        result = ResumeParser.parse(RESUME_MISSING_PROJECTS)
        assert result.projects == []

    def test_missing_summary_returns_none(self):
        result = ResumeParser.parse(RESUME_NO_SECTIONS)
        # No "SUMMARY" header → None (not a fabricated summary)
        assert result.summary is None

    def test_skills_still_extracted_without_skills_section(self):
        result = ResumeParser.parse(RESUME_NO_SECTIONS)
        assert "Python" in result.skills
        assert "Java" in result.skills

    def test_no_experience_section_returns_empty_list(self):
        result = ResumeParser.parse(EMAIL_ONLY)
        assert result.experience == []

    def test_no_education_section_returns_empty_list(self):
        result = ResumeParser.parse(EMAIL_ONLY)
        assert result.education == []


# ---------------------------------------------------------------------------
# Full-name heuristic
# ---------------------------------------------------------------------------

class TestFullNameExtraction:
    def test_valid_name_first_line(self):
        result = ResumeParser.parse("Jane Doe\njane@example.com")
        assert result.full_name == "Jane Doe"

    def test_name_with_middle_name(self):
        result = ResumeParser.parse("Mary Anne Johnson\nmary@example.com")
        assert result.full_name == "Mary Anne Johnson"

    def test_email_line_not_name(self):
        result = ResumeParser.parse("jane@example.com\nJane Doe")
        assert result.full_name == "Jane Doe"

    def test_section_header_not_name(self):
        result = ResumeParser.parse("EXPERIENCE\nJane Doe\njane@example.com")
        assert result.full_name == "Jane Doe"

    def test_all_caps_line_not_name(self):
        """An all-caps header line should not be returned as a name."""
        result = ResumeParser.parse("SUMMARY\nJohn Smith\njohn@email.com")
        assert result.full_name == "John Smith"


# ---------------------------------------------------------------------------
# No fabrication guarantee
# ---------------------------------------------------------------------------

class TestNoFabrication:
    def test_no_invented_summary(self):
        result = ResumeParser.parse("Bob Jones\nbob@email.com\n+1555000111")
        assert result.summary is None

    def test_no_invented_experience(self):
        result = ResumeParser.parse("Bob Jones\nbob@email.com")
        assert result.experience == []

    def test_no_invented_education(self):
        result = ResumeParser.parse("Bob Jones\nbob@email.com")
        assert result.education == []

    def test_no_invented_skills(self):
        result = ResumeParser.parse("I enjoy reading and travelling")
        assert result.skills == []


# ---------------------------------------------------------------------------
# Extended edge cases: Missing sections & Multiple sections
# ---------------------------------------------------------------------------

class TestMissingSectionsExtended:
    def test_missing_education_only(self):
        resume = """Sarah Connor
sarah@example.com

SUMMARY
Systems security specialist with 10 years experience.

EXPERIENCE
Security Lead | Cyberdyne | 2015 - 2023
  • Hardened distributed infrastructure
  • Built automated threat detection

SKILLS
Python, Linux, Docker, AWS
"""
        result = ResumeParser.parse(resume)
        assert result.full_name == "Sarah Connor"
        assert result.summary is not None
        assert len(result.experience) == 1
        assert result.education == []
        assert "Python" in result.skills

    def test_missing_experience_only(self):
        resume = """David Clark
david@example.com

SUMMARY
Recent computer science graduate with strong foundations.

EDUCATION
B.S. Computer Science
Stanford University
2024

SKILLS
Python, Java, Git
"""
        result = ResumeParser.parse(resume)
        assert result.full_name == "David Clark"
        assert result.experience == []
        assert len(result.education) == 1
        assert "Python" in result.skills

    def test_missing_summary_only(self):
        resume = """Michael Scott
michael@dundermifflin.com

EXPERIENCE
Regional Manager | Dunder Mifflin | 2010 - 2020
  • Managed branch sales

EDUCATION
B.A. Business Administration
Scranton University
2008

SKILLS
Git, PostgreSQL
"""
        result = ResumeParser.parse(resume)
        assert result.full_name == "Michael Scott"
        assert result.summary is None
        assert len(result.experience) == 1
        assert len(result.education) == 1

    def test_multiple_resume_sections_simultaneously(self):
        resume = """Elena Rostova
elena@example.com
+1-555-0199

SUMMARY
Full-stack polyglot developer and researcher.

EXPERIENCE
Senior Software Engineer | Alpha Lab | 2021 - Present
  • Microservices architecture with Spring Boot and Kubernetes

EDUCATION
Master of Science in Computer Science
MIT
2020

SKILLS
Python, Java, Spring Boot, Docker, Kubernetes, PostgreSQL, React, TypeScript

PROJECTS
ResumeIQ AI
  FastAPI AI microservice for resume matching
  https://github.com/elena/resumeiq

CERTIFICATIONS
AWS Certified Solutions Architect

AWARDS
Hackathon First Prize 2022
"""
        result = ResumeParser.parse(resume)
        assert result.full_name == "Elena Rostova"
        assert result.email == "elena@example.com"
        assert result.summary is not None
        assert len(result.experience) >= 1
        assert len(result.education) >= 1
        assert len(result.skills) >= 5
        assert len(result.projects) >= 1


# ---------------------------------------------------------------------------
# PDF Extractor edge cases
# ---------------------------------------------------------------------------

class TestPdfExtractorEdgeCases:
    def test_extract_empty_bytes(self):
        from app.services.pdf_extractor import PdfExtractor
        assert PdfExtractor.extract(b"") == ""

    def test_extract_corrupted_bytes(self):
        from app.services.pdf_extractor import PdfExtractor
        # Corrupted non-PDF binary bytes should not raise unhandled exception
        result = PdfExtractor.extract(b"\x00\xFF\xAA\x55" * 50)
        assert isinstance(result, str)
        assert result == ""


class TestAuditBugFixes:
    def test_education_year_extracts_full_four_digits(self):
        resume = """Alex Mercer
alex@example.com

EDUCATION
B.S. Computer Science
UC Berkeley
2018
"""
        result = ResumeParser.parse(resume)
        assert len(result.education) == 1
        assert result.education[0].year == "2018"

    def test_experience_company_strips_trailing_pipe(self):
        resume = """Alex Mercer
alex@example.com

EXPERIENCE
Senior Software Engineer | CloudScale Inc | Mar 2021 - Present
  - Built APIs
"""
        result = ResumeParser.parse(resume)
        assert len(result.experience) == 1
        assert result.experience[0].company == "CloudScale Inc"

    def test_certifications_extracted_from_section(self):
        resume = """Alex Mercer
alex@example.com

CERTIFICATIONS
- AWS Certified Solutions Architect
- CKA
"""
        result = ResumeParser.parse(resume)
        assert "AWS Certified Solutions Architect" in result.certifications
        assert "CKA" in result.certifications


class TestPhase2ResumeParsingImprovements:
    def test_pdf_extractor_normalizes_cid_del_pua_and_unicode_bullets(self):
        raw_extracted = (
            "PROJECT EXPERIENCE\n"
            "(cid:127) Built FastAPI backend service\n"
            "\x7f Integrated PostgreSQL indexing\n"
            "\uf0b7 Added Redis caching layer\n"
            "● Deployed Docker containers\n"
            "Regular sentence with (cid:127) inside should stay untouched"
        )
        with patch.object(PdfExtractor, "_extract_with_pdfplumber", return_value=raw_extracted):
            cleaned = PdfExtractor.extract(b"%PDF-1.4 dummy")

        lines = cleaned.splitlines()
        assert lines[1] == "• Built FastAPI backend service"
        assert lines[2] == "• Integrated PostgreSQL indexing"
        assert lines[3] == "• Added Redis caching layer"
        assert lines[4] == "• Deployed Docker containers"
        assert lines[5] == "Regular sentence with (cid:127) inside should stay untouched"

    def test_section_headers_and_soft_skills_isolation(self):
        resume = """Priya Verma
priya@example.com

## 1. Professional Summary
Backend engineer specializing in Python APIs.

**2. Core Competencies**
Python, FastAPI, PostgreSQL, Docker

INTERNSHIPS
Software Engineering Intern | DevCorp | May 2024 - Aug 2024
• Implemented REST endpoints

ACADEMIC PROJECTS
Task Queue Engine
• Built async worker queue with Redis

SOFT SKILLS
Communication, Leadership, Problem Solving

CERTIFICATIONS
• AWS Certified Developer

ACHIEVEMENTS
• Winner of National Hackathon 2024
"""
        result = ResumeParser.parse(resume)
        assert result.full_name == "Priya Verma"
        assert "Python" in result.skills
        assert len(result.experience) == 1
        assert result.experience[0].company == "DevCorp"
        assert len(result.projects) == 1
        assert result.projects[0].name == "Task Queue Engine"
        assert result.certifications == ["AWS Certified Developer"]
        assert "Communication, Leadership, Problem Solving" not in result.certifications

    def test_education_full_degree_and_separated_institution_dates(self):
        resume = """Aarav Sharma
aarav@example.com

EDUCATION
Bachelor of Technology (B.Tech), Computer Science and Engineering
ABC Institute of Technology | 2022–2026
"""
        result = ResumeParser.parse(resume)
        assert len(result.education) == 1
        edu = result.education[0]
        assert edu.degree == "Bachelor of Technology (B.Tech), Computer Science and Engineering"
        assert edu.institution == "ABC Institute of Technology"
        assert edu.year == "2026"

    def test_education_single_line_formats(self):
        resume = """Neha Kapoor
neha@example.com

EDUCATION
B.S. Computer Science | Stanford University | 2018-2022
M.Tech in Data Science - IIT Delhi, 2024
"""
        result = ResumeParser.parse(resume)
        assert len(result.education) == 2
        assert result.education[0].degree == "B.S. Computer Science"
        assert result.education[0].institution == "Stanford University"
        assert result.education[0].year == "2022"
        assert result.education[1].degree == "M.Tech in Data Science"
        assert result.education[1].institution == "IIT Delhi"
        assert result.education[1].year == "2024"

    def test_wrapped_project_bullet_does_not_create_fake_project_title(self):
        resume = """Aarav Sharma
aarav@example.com

PROJECT EXPERIENCE
ResumeIQ ATS Analyzer
(cid:127) Built REST API using FastAPI and PostgreSQL for multi-tenant
  document parsing and skill extraction pipelines
(cid:127) Implemented ONNX Runtime embedding matching

Invoice Automation System
● Automated PDF invoice parsing using Python
"""
        # Simulate canonical normalization already applied by PdfExtractor (and verify raw fallback too)
        result = ResumeParser.parse(resume)
        assert len(result.projects) == 2
        assert [p.name for p in result.projects] == [
            "ResumeIQ ATS Analyzer",
            "Invoice Automation System",
        ]
        assert "PostgreSQL" in result.projects[0].technologies
        assert "ONNX" in result.projects[0].technologies or "FastAPI" in result.projects[0].technologies
    def test_numbered_projects_with_technologies_lines(self):
        resume = """Aarav Sharma

PROJECTS

1. Smart Job Portal
Technologies: Java, Spring Boot, MySQL, React.js, JWT
- Developed a job portal with authentication.

2. Online Banking Management System
Technologies: Java, Spring Boot, MySQL, Spring Security
- Implemented secure banking transactions.

3. Employee Management System
Technologies: Java, Hibernate, Spring Boot, PostgreSQL
- Built employee management features.
"""
        result = ResumeParser.parse(resume)

        assert len(result.projects) == 3
        assert [p.name for p in result.projects] == [
            "1. Smart Job Portal",
            "2. Online Banking Management System",
            "3. Employee Management System",
        ]

        assert "React" in result.projects[0].technologies
        assert "Spring Security" in result.projects[1].technologies
        assert "Hibernate" in result.projects[2].technologies
    def test_synthetic_aarav_sharma_resume_pipeline(self):
        raw_pdf_text = """Aarav Sharma
aarav.sharma@example.com | +91-9876543210

PROFESSIONAL SUMMARY
Motivated Computer Science student with hands-on experience building Python backend services and REST APIs.

EDUCATION
Bachelor of Technology (B.Tech), Computer Science and Engineering
ABC Institute of Technology | 2022–2026

TECHNICAL SKILLS
Python, FastAPI, Django, PostgreSQL, Docker, Git, REST APIs

PROJECT EXPERIENCE
ResumeIQ Backend
(cid:127) Developed FastAPI endpoints for PDF and DOCX parsing
(cid:127) Integrated PostgreSQL persistence and query optimization
(cid:127) Containerized Python AI service using Docker

Real-Time Chat Server
(cid:127) Built WebSocket messaging broker with FastAPI
(cid:127) Implemented JWT authentication and Redis pub/sub
(cid:127) Wrote 40+ automated pytest unit tests

E-Commerce Inventory API
(cid:127) Designed CRUD microservice with Django and PostgreSQL
(cid:127) Configured CI workflows with GitHub Actions
(cid:127) Added structured logging and request validation

SOFT SKILLS
Communication, Teamwork, Time Management

CERTIFICATIONS
Postman API Fundamentals Student Expert
"""
        with patch.object(PdfExtractor, "_extract_with_pdfplumber", return_value=raw_pdf_text):
            extracted = PdfExtractor.extract(b"%PDF-1.4 synthetic")

        parsed = ResumeParser.parse(extracted)
        ats = AtsScorer.score(extracted, "Python FastAPI PostgreSQL Docker backend developer")

        assert parsed.full_name == "Aarav Sharma"
        assert len(parsed.education) == 1
        assert parsed.education[0].degree == "Bachelor of Technology (B.Tech), Computer Science and Engineering"
        assert parsed.education[0].institution == "ABC Institute of Technology"
        assert parsed.education[0].year == "2026"
        assert len(parsed.projects) == 3
        assert parsed.certifications == ["Postman API Fundamentals Student Expert"]
        assert ats.format_score == 80
        assert "experience" not in AtsScorer.detected_standard_sections(extracted)




