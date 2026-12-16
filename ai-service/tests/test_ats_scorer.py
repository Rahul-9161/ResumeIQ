"""Tests for AtsScorer — scoring methodology and normalisation."""

from app.schemas.analyze import AtsScoreDetail, PreferredSkillsDetail, SkillGapDetail
from app.schemas.parse import JobParseResponse, ResumeParseResponse
from app.services.ats_scorer import AtsScorer
from app.services.recommendation_engine import RecommendationEngine

PLAIN_TEXT = "I have experience in software development."
STRUCTURED_RESUME = "\n".join(
    ["John Doe"]
    + ["• Built REST APIs with Python" for _ in range(12)]
    + ["Experience", "Education", "Skills", "Summary", "Projects", "Objective"]
    + ["Developed scalable microservices"] * 10
)
PYTHON_JD = (
    "We need a Python developer with experience in Django, PostgreSQL, "
    "Docker, Kubernetes, AWS, REST APIs, Git, CI/CD, and microservices."
)
MATCHING_RESUME = (
    "5 years of Python development. Used Django, PostgreSQL, Docker, "
    "Kubernetes, AWS, REST APIs, Git, CI/CD, and microservices."
)
EMPTY_RESUME = ""


class TestFormatScore:
    def test_format_score_zero_for_unformatted(self):
        """Baseline must be 0, not 50 — unformatted text gets no format credit."""
        score = AtsScorer._format_score(PLAIN_TEXT)
        assert score == 0, f"Expected 0, got {score}"

    def test_format_score_increases_with_bullets(self):
        resume_with_bullets = "\n".join(f"• Point {i}" for i in range(10))
        score = AtsScorer._format_score(resume_with_bullets)
        assert score > 0

    def test_format_score_increases_with_many_lines(self):
        long_resume = "\n".join(["line"] * 25)
        score = AtsScorer._format_score(long_resume)
        assert score > 0

    def test_format_score_max_100(self):
        resume = "\n".join(["• Point"] * 20 + ["line"] * 25)
        assert AtsScorer._format_score(resume) <= 100

    def test_format_score_two_bullets_gives_20(self):
        resume = "• A\n• B\n"
        score = AtsScorer._format_score(resume)
        # 2 bullets → +20 bullet, <10 lines → +0 length
        assert score == 20

    def test_format_score_five_bullets_plus_lines(self):
        resume = "\n".join(["• Point"] * 5 + ["line"] * 11)
        score = AtsScorer._format_score(resume)
        # 5 bullets → +40, 11+ lines → +20 → 60
        assert score == 60


class TestKeywordMatchScore:
    def test_zero_when_no_job_words(self):
        assert AtsScorer._keyword_match_score("Python developer", "") == 0

    def test_full_match_gives_100(self):
        """When resume and JD share all meaningful words, score should be high."""
        score = AtsScorer._keyword_match_score(MATCHING_RESUME, PYTHON_JD)
        assert score >= 70

    def test_no_match_gives_low_score(self):
        score = AtsScorer._keyword_match_score(
            "I love cooking pasta at home",
            "Python Django PostgreSQL Docker AWS Kubernetes"
        )
        assert score == 0

    def test_stopwords_filtered(self):
        """Stopwords in both resume and JD should not inflate the score."""
        resume = "the and for are with the and for"
        jd = "the and for are with"
        # After filtering stopwords, both sets are empty → 0
        score = AtsScorer._keyword_match_score(resume, jd)
        assert score == 0

    def test_technical_words_counted(self):
        """'docker', 'python', 'kubernetes' are NOT stopwords — they should count."""
        score = AtsScorer._keyword_match_score(
            "docker python kubernetes",
            "docker python kubernetes"
        )
        assert score == 100

    def test_capped_at_100(self):
        resume = " ".join(["python"] * 200)
        jd = "python"
        assert AtsScorer._keyword_match_score(resume, jd) == 100


class TestSectionScore:
    def test_zero_for_empty(self):
        assert AtsScorer._section_completeness_score("") == 0

    def test_full_score_all_sections_present(self):
        resume = "experience education skills summary objective projects"
        assert AtsScorer._section_completeness_score(resume) == 100

    def test_partial_sections(self):
        resume = "experience education skills"
        score = AtsScorer._section_completeness_score(resume)
        assert 0 < score < 100


class TestLengthScore:
    def test_ideal_range_gives_100(self):
        resume = " ".join(["word"] * 500)
        assert AtsScorer._length_score(resume) == 100

    def test_very_short_gives_low_score(self):
        resume = "short resume"
        score = AtsScorer._length_score(resume)
        assert score <= 20

    def test_very_long_does_not_give_zero(self):
        resume = " ".join(["word"] * 2000)
        assert AtsScorer._length_score(resume) >= 50


class TestTotalScore:
    def test_total_normalised_0_to_100(self):
        result = AtsScorer.score(STRUCTURED_RESUME, PYTHON_JD)
        assert 0 <= result.total <= 100

    def test_empty_resume_low_total(self):
        result = AtsScorer.score(EMPTY_RESUME, PYTHON_JD)
        assert result.total < 30

    def test_matching_resume_higher_than_mismatched(self):
        good = AtsScorer.score(MATCHING_RESUME, PYTHON_JD)
        bad = AtsScorer.score("I enjoy hiking and cooking pasta", PYTHON_JD)
        assert good.total > bad.total

    def test_score_detail_fields_present(self):
        result = AtsScorer.score(MATCHING_RESUME, PYTHON_JD)
        assert hasattr(result, "total")
        assert hasattr(result, "keyword_match")
        assert hasattr(result, "format_score")
        assert hasattr(result, "section_score")

    def test_empty_job_description(self):
        result = AtsScorer.score("Python developer with Docker", "")
        assert result.keyword_match == 0
        assert 0 <= result.total <= 100

    def test_empty_resume_and_empty_jd(self):
        result = AtsScorer.score("", "")
        assert result.keyword_match == 0
        assert result.section_score == 0
        assert result.format_score == 0
        assert 0 <= result.total <= 100

    def test_no_matching_skills(self):
        result = AtsScorer.score(
            "Chef with Italian culinary expertise pasta pizza risotto baking.",
            "Kubernetes, Terraform, AWS, Docker, CI/CD pipeline automation.",
        )
        assert result.keyword_match == 0

    def test_complete_skill_matching(self):
        jd = "Python Django PostgreSQL Docker Kubernetes"
        resume = "Python Django PostgreSQL Docker Kubernetes microservices backend development."
        result = AtsScorer.score(resume, jd)
        assert result.keyword_match == 100

    def test_format_score_exact_boundaries(self):
        # 0 bullets, < 10 lines -> 0
        assert AtsScorer._format_score("one line") == 0
        # 2 bullets, < 10 lines -> 20
        assert AtsScorer._format_score("• one\n• two") == 20
        # 5 bullets, < 10 lines -> 40
        assert AtsScorer._format_score("\n".join(f"• item {i}" for i in range(5))) == 40
        # 5 bullets, >= 10 lines -> 40 + 20 = 60
        assert AtsScorer._format_score("\n".join(f"• item {i}" for i in range(5)) + "\n" + "\n".join(["line"] * 6)) == 60
        # 10 bullets, >= 20 lines -> 60 + 40 = 100
        assert AtsScorer._format_score("\n".join(f"• item {i}" for i in range(10)) + "\n" + "\n".join(["line"] * 15)) == 100

    def test_score_normalization_extremes(self):
        # Extremely huge resume with massive bullets
        huge_resume = "\n".join(["• " + "Python " * 20] * 500)
        res = AtsScorer.score(huge_resume, "Python")
        assert 0 <= res.total <= 100
        assert 0 <= res.format_score <= 100
        assert 0 <= res.keyword_match <= 100
        assert 0 <= res.section_score <= 100


class TestPhase2FormattingAndSections:
    def test_format_score_recognizes_pdf_cid_del_pua_and_unicode_bullets(self):
        pdf_cid_resume = "\n".join(f"(cid:127) Built API {i}" for i in range(9)) + "\n" + "\n".join(
            f"Context {i}" for i in range(12)
        )
        del_resume = "\n".join(f"\x7f Built API {i}" for i in range(9)) + "\n" + "\n".join(
            f"Context {i}" for i in range(12)
        )
        unicode_resume = (
            "● Point one\n"
            "◦ Point two\n"
            "▪ Point three\n"
            "‣ Point four\n"
            "\uf0b7 Point five\n"
            "● Point six\n"
            "◦ Point seven\n"
            "▪ Point eight\n"
            "‣ Point nine\n"
            + "\n".join(f"Line {i}" for i in range(12))
        )
        assert AtsScorer._format_score(pdf_cid_resume) == 80
        assert AtsScorer._format_score(del_resume) == 80
        assert AtsScorer._format_score(unicode_resume) == 80

    def test_section_completeness_ignores_prose_false_positives(self):
        resume_with_summary_prose = "\n".join(
            [
                "Aarav Sharma",
                "PROFESSIONAL SUMMARY",
                "Computer Science undergraduate with hands-on experience building REST APIs and real project workflows.",
                "EDUCATION",
                "Bachelor of Technology | ABC Institute of Technology | 2022-2026",
                "TECHNICAL SKILLS",
                "Python, FastAPI, PostgreSQL",
                "PROJECT EXPERIENCE",
                "• Built ATS backend service",
            ]
        )
        detected = AtsScorer.detected_standard_sections(resume_with_summary_prose)
        assert "summary" in detected
        assert "education" in detected
        assert "skills" in detected
        assert "projects" in detected
        # "hands-on experience" in summary prose must not spoof an EXPERIENCE heading
        assert "experience" not in detected
        assert AtsScorer._section_completeness_score(resume_with_summary_prose) == 66

    def test_section_completeness_detects_decorated_and_internship_headings(self):
        decorated_resume = "\n".join(
            [
                "## Professional Summary",
                "Backend engineer.",
                "1. Technical Skills",
                "Python, SQL",
                "**Project Experience**",
                "• Resume analyzer",
                "INTERNSHIPS",
                "Software Intern at Acme",
                "## Education",
                "B.Tech",
            ]
        )
        detected = AtsScorer.detected_standard_sections(decorated_resume)
        assert {"summary", "skills", "projects", "experience", "education"}.issubset(detected)

    def test_recommendations_align_with_nine_bullets_and_detected_sections(self):
        raw_resume = "\n".join(
            [
                "Aarav Sharma",
                "PROFESSIONAL SUMMARY",
                "Hands-on experience developing Python microservices.",
                "EDUCATION",
                "Bachelor of Technology, CSE",
                "TECHNICAL SKILLS",
                "Python, FastAPI, Docker",
                "PROJECT EXPERIENCE",
            ]
            + [f"• Implemented feature module {i}" for i in range(9)]
            + [f"Detail line {i}" for i in range(10)]
        )
        resume_obj = ResumeParseResponse(
            full_name="Aarav Sharma",
            summary="Hands-on experience developing Python microservices.",
            skills=["Python", "FastAPI", "Docker"],
            raw_text=raw_resume,
        )
        job_obj = JobParseResponse(required_skills=["Python"], preferred_skills=[])
        ats = AtsScorer.score(raw_resume, "Python developer")
        assert ats.format_score == 80

        recs = RecommendationEngine.generate(
            resume=resume_obj,
            job=job_obj,
            ats_score=ats,
            semantic_score=75.0,
            skill_gap=SkillGapDetail(matching=["Python"], missing=[], additional=["FastAPI"], match_rate=1.0),
            preferred_skills=PreferredSkillsDetail(),
        )
        assert not any("bullet" in r.lower() for r in recs)
        assert any("experience" in r.lower() and "missing standard section" in r.lower() for r in recs)
        # Ensure ats_score and AtsScoreDetail stay imported and valid
        assert isinstance(ats, AtsScoreDetail)


class TestPhase3KeywordMatchingAndRecommendations:
    def test_punctuated_and_dotted_technical_tokens_preserved(self):
        jd = "CI/CD, C++, C#, .NET, Node.js"
        resume = "Production stack: c++, c#, .NET, NodeJS, and cicd"
        assert AtsScorer._keyword_match_score(resume, jd) == 100

    def test_singular_plural_normalization_for_technical_terms(self):
        jd = "REST API, Microservice, and Database pipelines"
        resume = "Built REST APIs, Microservices, and Databases pipeline"
        assert AtsScorer._keyword_match_score(resume, jd) == 100

    def test_technical_plural_stems_and_domain_guards(self):
        # example.net must never match .NET
        assert AtsScorer._keyword_match_score("Visit example.net today", "Requires .NET") == 0
        # Repeated resume keyword must not inflate score against multiple distinct JD terms
        assert AtsScorer._keyword_match_score(
            "Python " * 50,
            "Python Django PostgreSQL Docker",
        ) == 25

    def test_missing_technical_keywords_and_actionable_recommendations(self):
        resume_text = "Python FastAPI PostgreSQL developer with SQLAlchemy experience."
        jd_text = (
            "Required: Python, FastAPI, PostgreSQL, Docker, Kubernetes, Redis, CI/CD.\n"
            "Preferred: Terraform"
        )
        missing_kw = AtsScorer.missing_technical_keywords(
            resume_text,
            jd_text,
            exclude={"Docker", "Kubernetes"},
            limit=5,
        )
        assert "Python" not in missing_kw
        assert "Docker" not in missing_kw
        assert "Kubernetes" not in missing_kw
        assert "Redis" in missing_kw or "CI/CD" in missing_kw

        ats = AtsScorer.score(resume_text, jd_text)
        recs = RecommendationEngine.generate(
            resume=ResumeParseResponse(
                skills=["Python", "FastAPI", "PostgreSQL", "SQLAlchemy"],
                raw_text=resume_text,
            ),
            job=JobParseResponse(
                required_skills=["Python", "FastAPI", "PostgreSQL", "Docker", "Kubernetes", "Redis"],
                preferred_skills=["Terraform"],
            ),
            ats_score=ats,
            semantic_score=70.0,
            skill_gap=SkillGapDetail(
                matching=["FastAPI", "PostgreSQL", "Python"],
                missing=["Docker", "Kubernetes", "Redis"],
                additional=["SQLAlchemy"],
                match_rate=0.5,
            ),
            preferred_skills=PreferredSkillsDetail(
                preferred_skills=["Terraform"],
                matching=[],
                missing=["Terraform"],
            ),
            job_text=jd_text,
        )
        keyword_rec = next(r for r in recs if r.startswith("Keyword match is"))
        assert "CI/CD" in keyword_rec
        # Missing required/preferred skills already shown in recs 1/2 are not repeated
        assert "Docker" not in keyword_rec
        assert "Terraform" not in keyword_rec




