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
        # Fresher profile against unspecified JD receives full fresher-aware section score
        assert AtsScorer._section_completeness_score(resume_with_summary_prose) == 100
        # Explicitly experienced JD still flags missing Experience (4/5 = 80%)
        assert (
            AtsScorer._section_completeness_score(
                resume_with_summary_prose,
                "Senior Backend Engineer with 4+ years of industry experience.",
            )
            == 80
        )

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
                "Bachelor of Technology, CSE | 2022–2026",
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

        # Against unclear/fresher JD ("Python developer"), Aarav-style fresher resume
        # is not penalized for missing Objective or formal Experience
        recs_fresher = RecommendationEngine.generate(
            resume=resume_obj,
            job=job_obj,
            ats_score=ats,
            semantic_score=75.0,
            skill_gap=SkillGapDetail(matching=["Python"], missing=[], additional=["FastAPI"], match_rate=1.0),
            preferred_skills=PreferredSkillsDetail(),
            job_text="Python developer",
        )
        assert not any("bullet" in r.lower() for r in recs_fresher)
        assert not any("objective" in r.lower() for r in recs_fresher)
        assert not any("missing standard section" in r.lower() for r in recs_fresher)

        # Against explicitly experienced JD (4+ years experience), Experience IS expected
        exp_jd = "Senior Python Developer with 4+ years of production backend experience."
        ats_exp = AtsScorer.score(raw_resume, exp_jd)
        recs_exp = RecommendationEngine.generate(
            resume=resume_obj,
            job=job_obj,
            ats_score=ats_exp,
            semantic_score=75.0,
            skill_gap=SkillGapDetail(matching=["Python"], missing=[], additional=["FastAPI"], match_rate=1.0),
            preferred_skills=PreferredSkillsDetail(),
            job_text=exp_jd,
        )
        assert any("experience" in r.lower() and "missing standard section" in r.lower() for r in recs_exp)
        assert not any("objective" in r.lower() for r in recs_exp)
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


class TestPhase4AtsScoringImprovements:
    def test_fresher_aware_sections_summary_objective_and_internships(self):
        # 1. Experienced 5-section resume with Summary and NO Objective scores 100
        senior_resume = "\n".join(
            [
                "PROFESSIONAL SUMMARY",
                "Senior backend engineer.",
                "WORK EXPERIENCE",
                "Staff Engineer at Acme",
                "EDUCATION",
                "B.S. Computer Science",
                "TECHNICAL SKILLS",
                "Python, PostgreSQL",
                "PROJECTS",
                "Distributed Queue",
            ]
        )
        score_sr, missing_sr = AtsScorer.evaluate_sections(
            senior_resume,
            "Senior Python Developer with 5+ years of backend experience.",
        )
        assert score_sr == 100
        assert missing_sr == []

        # 2. Internship / Training counts as Experience evidence
        intern_resume = "\n".join(
            [
                "CAREER SUMMARY",
                "CS graduate.",
                "INTERNSHIPS",
                "Backend Intern at CloudCo",
                "EDUCATION",
                "B.Tech CS",
                "SKILLS",
                "Python",
                "PROJECTS",
                "API Service",
            ]
        )
        score_intern, missing_intern = AtsScorer.evaluate_sections(
            intern_resume,
            "Senior Backend Engineer requiring 3+ years experience.",
        )
        assert score_intern == 100
        assert missing_intern == []

        # 3. Fresher role avoids penalizing Aarav-style profile lacking Experience
        fresher_resume = "\n".join(
            [
                "PROFESSIONAL SUMMARY",
                "Computer Science graduate.",
                "EDUCATION",
                "B.Tech, 2022–2026",
                "TECHNICAL SKILLS",
                "Python, FastAPI, SQL",
                "PROJECTS",
                "ResumeIQ",
            ]
        )
        score_fr, missing_fr = AtsScorer.evaluate_sections(
            fresher_resume,
            "Entry-level Python Developer (Fresher, 0-1 years).",
        )
        assert score_fr == 100
        assert missing_fr == []

        # 4. Sparse unclear resume without fresher/project evidence is NOT assumed fresher
        sparse_resume = "SUMMARY\nDeveloper\nEDUCATION\nB.S.\nSKILLS\nPython"
        score_sparse, missing_sparse = AtsScorer.evaluate_sections(sparse_resume, "")
        assert score_sparse < 100
        assert "Experience" in missing_sparse

    def test_inline_section_headings_detected(self):
        inline_resume = "\n".join(
            [
                "SUMMARY: Motivated backend developer building scalable Python APIs and data systems.",
                "SKILLS: Python, FastAPI, PostgreSQL, Docker",
                "EDUCATION: B.Tech Computer Science, ABC Institute, 2026",
                "EXPERIENCE: Software Intern at Beta Corp",
                "PROJECTS: ResumeIQ Analyzer",
            ]
        )
        detected = AtsScorer.detected_standard_sections(inline_resume)
        assert {"summary", "skills", "education", "experience", "projects"}.issubset(detected)
        score, missing = AtsScorer.evaluate_sections(inline_resume)
        assert score == 100
        assert missing == []

    def test_technical_acronyms_and_compounds_preserved_without_splitting(self):
        jd = "AI, ML, UI, UX, QA, DB, OS, AWS S3, Spring Boot, Machine Learning, GitHub Actions, REST API"
        resume = "AI ML UI UX QA DB OS AWS S3 Spring Boot Machine Learning GitHub Actions REST APIs"
        assert AtsScorer._keyword_match_score(resume, jd) == 100

        # Splitting compound must NOT give false single-word matches
        assert AtsScorer._keyword_match_score(
            "Spring cleaning and leather boot actions on a learning machine",
            "Spring Boot, GitHub Actions, Machine Learning",
        ) == 0

    def test_generic_jd_prose_verbs_and_restful_not_recommended(self):
        resume_text = "\n".join(
            [
                "PROFESSIONAL SUMMARY",
                "Python backend engineer with FastAPI, PostgreSQL, SQL, and REST APIs.",
                "TECHNICAL SKILLS",
                "Python, FastAPI, PostgreSQL, SQL, Git, Docker, Linux, Flask, MongoDB",
                "EDUCATION",
                "B.Tech, 2022–2026",
                "PROJECTS",
                "• Built REST API using FastAPI and PostgreSQL",
            ]
        )
        jd_text = (
            "We are looking for an enthusiastic Python Backend Developer to develop, "
            "maintain, and integrate RESTful backend services.\n"
            "Required: Python, FastAPI, PostgreSQL, SQL, Git, Docker, Linux.\n"
            "Preferred: Redis, CI/CD"
        )
        missing = AtsScorer.missing_technical_keywords(
            resume_text, jd_text, exclude={"Redis", "CI/CD"}, limit=5
        )
        for bad in ("enthusiastic", "develop", "maintain", "integrate", "RESTful"):
            assert bad not in missing

        # Verify real missing technical compounds/acronyms are still suggested
        missing_with_tech = AtsScorer.missing_technical_keywords(
            resume_text,
            jd_text + "\nAlso uses Kubernetes, Terraform, and AWS S3.",
            exclude=set(),
            limit=5,
        )
        assert {"CI/CD", "Kubernetes", "Redis", "S3", "Terraform"}.intersection(set(missing_with_tech))

    def test_length_and_formatting_empty_symbols_blank_lines_and_numbered_bullets(self):
        # Empty or punctuation-only resume scores 0
        assert AtsScorer._length_score("") == 0
        assert AtsScorer._length_score("• • | -") == 0
        assert AtsScorer.score("", "").total == 0

        # Standalone bullet/pipe glyphs do not count toward 300-word length threshold
        padded_symbols = ("• " * 100) + " ".join(["Python"] * 150)
        assert AtsScorer._length_score(padded_symbols) == 50  # 150 / 300 = 50

        # Blank newlines do not inflate line count inside _format_score
        blank_padded = "\n".join(f"• Point {i}" for i in range(10)) + "\n" * 20
        assert AtsScorer._format_score(blank_padded) == 80  # 60 bullets + 20 lines (10 non-empty)

        # Numbered bullets recognized; 4-digit years like 2022. or 2026. ignored
        numbered = "\n".join(f"{i}. Built backend feature {i}" for i in range(1, 11))
        assert AtsScorer._format_score(numbered) == 80
        years_only = "2022. Graduated\n2026. Completed project\n2024. Interned\n2025. Published"
        assert AtsScorer._format_score(years_only) == 0

    def test_semantic_matcher_empty_and_long_document_chunking(self):
        from unittest.mock import MagicMock, patch

        import numpy as np

        from app.services.semantic_matcher import SemanticMatcher

        # Empty/whitespace inputs short-circuit to 0.0 safely
        mock_model = MagicMock()
        with patch("app.services.semantic_matcher.ModelManager.get", return_value=mock_model):
            assert SemanticMatcher.similarity("", "Python backend JD") == 0.0
            assert SemanticMatcher.similarity("Python resume", "   \n  ") == 0.0
        mock_model.encode.assert_not_called()

        # Long resume (> 256 tokens) where key matching phrase sits near the END
        class _FakeTokenizer:
            def encode(self, txt: str):
                class _Enc:
                    def __init__(self, n: int):
                        self.ids = [1] * min(n, 256)
                return _Enc(len(txt.split()) * 2)

        class _BagModel:
            max_seq_length = 256
            tokenizer = _FakeTokenizer()

            def encode(self, texts, convert_to_tensor=False):
                # Dimension 0 tracks filler tokens; Dimension 1 tracks Kubernetes/Terraform signal
                vecs = []
                for t in texts:
                    low = t.lower()
                    has_k8s = 1.0 if ("kubernetes" in low or "terraform" in low) else 0.0
                    vecs.append([0.2, has_k8s])
                return np.asarray(vecs, dtype=np.float32)

        long_prefix = " ".join(["general overview background company culture"] * 45)
        long_resume = long_prefix + " Designed Kubernetes and Terraform clusters in production."
        short_jd = "Seeking Kubernetes and Terraform platform engineer."

        with patch("app.services.semantic_matcher.ModelManager.get", return_value=_BagModel()):
            sim = SemanticMatcher.similarity(long_resume, short_jd)
            assert sim > 0.70, f"Tail chunk signal should yield high similarity, got {sim}"

    def test_semantic_chunking_2000_word_tail_dense_slashes_and_giant_identifiers(self):
        import re as _re
        from unittest.mock import patch

        import numpy as np

        from app.services.semantic_matcher import _MAX_CHUNKS_PER_DOC, SemanticMatcher

        class _StrictSubwordTokenizer:
            def encode(self, txt: str):
                # Split on whitespace and non-alphanumeric separators plus 6-char subword slices
                # plus [CLS] and [SEP] (2 special tokens), truncated at 256 like HuggingFace ONNX.
                tokens = ["[CLS]"]
                for piece in _re.findall(r"[A-Za-z0-9]+|[^A-Za-z0-9\s]", txt):
                    for i in range(0, len(piece), 6):
                        tokens.append(piece[i : i + 6])
                tokens.append("[SEP]")

                class _Enc:
                    def __init__(self, ids: list[str]):
                        self.ids = ids

                return _Enc(tokens[:256])

        class _StrictModel:
            max_seq_length = 256
            tokenizer = _StrictSubwordTokenizer()

            def __init__(self):
                self.encode_calls = []

            def encode(self, texts, convert_to_tensor=False):
                self.encode_calls.append(list(texts))
                return np.ones((len(texts), 8), dtype=np.float32)

        model = _StrictModel()

        # 1. 2,000-word document captures tail keyword within <= 16 chunks
        long_2000 = ("general engineering experience " * 666) + "UniqueTailKubernetesSkill"
        chunks_2000 = SemanticMatcher._build_chunks(long_2000, model, 256)
        assert 1 < len(chunks_2000) <= _MAX_CHUNKS_PER_DOC
        assert any("UniqueTailKubernetesSkill" in c for c in chunks_2000)
        assert all(len(model.tokenizer.encode(c).ids) < 256 for c in chunks_2000)

        # 2. Slash/hyphen/version-heavy document never hits 256 truncation
        dense_slashes = "FastAPI/PostgreSQL/Kubernetes/GitHub-Actions micro-service-v2.1 " * 60
        chunks_dense = SemanticMatcher._build_chunks(dense_slashes, model, 256)
        assert len(chunks_dense) > 1
        assert all(len(model.tokenizer.encode(c).ids) < 256 for c in chunks_dense)

        # 3. Giant zero-space identifier splits cleanly < 256 tokens
        giant_ident = "ClusterNamespace/DeploymentPipeline-v2026/" * 45 + "TailMarker"
        chunks_giant = SemanticMatcher._build_chunks(giant_ident, model, 256)
        assert len(chunks_giant) > 1
        assert all(len(model.tokenizer.encode(c).ids) < 256 for c in chunks_giant)
        assert any("TailMarker" in c for c in chunks_giant)

        # 4. Short document keeps exact original single-pass call
        with patch("app.services.semantic_matcher.ModelManager.get", return_value=model):
            SemanticMatcher.similarity("Python backend developer", "FastAPI SQL service")
        assert model.encode_calls[-1] == ["Python backend developer", "FastAPI SQL service"]

    def test_experienced_jd_with_incidental_intern_mention_evaluates_experience(self):
        fresher_resume = "\n".join(
            [
                "PROFESSIONAL SUMMARY",
                "Computer Science graduate.",
                "EDUCATION",
                "B.Tech, 2022–2026",
                "TECHNICAL SKILLS",
                "Python, FastAPI, PostgreSQL",
                "PROJECTS",
                "• Built ResumeIQ backend",
            ]
        )
        # Explicit Senior + 5+ years takes precedence over incidental intern mentoring
        senior_with_intern = "Senior Engineer with 5+ years experience; mentor a summer intern."
        score_exp, missing_exp = AtsScorer.evaluate_sections(fresher_resume, senior_with_intern)
        assert score_exp == 80
        assert missing_exp == ["Experience"]

        # Genuine entry-level (0-2 years, fresher) keeps fresher evaluation
        entry_jd = "Entry-level Backend Engineer (0-2 years experience, fresher welcome)."
        score_fr, missing_fr = AtsScorer.evaluate_sections(fresher_resume, entry_jd)
        assert score_fr == 100
        assert missing_fr == []

    def test_project_bullet_tech_stack_does_not_spoof_skills_section(self):
        project_only = "\n".join(
            [
                "PROJECTS:",
                "- Tech Stack: Python, FastAPI",
                "- Developed a backend application.",
            ]
        )
        detected = AtsScorer.detected_standard_sections(project_only)
        assert "projects" in detected
        assert "skills" not in detected

        # Unambiguous inline SKILLS: remains supported
        with_skills = project_only + "\nSKILLS: Python, Java"
        detected_both = AtsScorer.detected_standard_sections(with_skills)
        assert {"projects", "skills"}.issubset(detected_both)

    def test_technical_tool_recommendations_without_ordinary_capitalized_prose(self):
        resume_text = "Python backend developer using FastAPI, PostgreSQL, Docker."
        jd_text = (
            "Collaborate closely across engineering teams on Monday.\n"
            "Tools required: Grafana, Prometheus, Airflow, gRPC, OAuth2.\n"
            "Participate in Enthusiastic architecture reviews."
        )
        missing = AtsScorer.missing_technical_keywords(resume_text, jd_text, limit=8)
        assert {"Grafana", "Prometheus", "Airflow", "gRPC", "OAuth2"}.issubset(set(missing))
        for non_tech in ("Collaborate", "Monday", "Participate", "Enthusiastic"):
            assert non_tech not in missing

    def test_educational_qualifications_excluded_from_technical_recommendations(self):
        aarav_resume = "\n".join(
            [
                "Aarav Sharma",
                "PROFESSIONAL SUMMARY",
                "Python backend developer skilled in FastAPI and SQL.",
                "EDUCATION",
                "Bachelor of Technology (B.Tech), Computer Science and Engineering",
                "ABC Institute of Technology | 2022–2026",
                "TECHNICAL SKILLS",
                "Python, FastAPI, PostgreSQL, SQL, Git, Docker",
                "PROJECTS",
                "• Built REST API service with FastAPI",
            ]
        )
        jd_text = (
            "Education: B.Tech, B.E., BCA, or MCA in CSE with good CGPA (GATE preferred, MBA/MSc/PhD welcome).\n"
            "Required Technical Skills: Python, FastAPI, PostgreSQL, SQL, Git, Docker.\n"
            "Preferred Stack: Grafana, Prometheus, Airflow, gRPC, OAuth2."
        )
        missing = AtsScorer.missing_technical_keywords(aarav_resume, jd_text, limit=10)
        for degree_term in ("BCA", "MCA", "CSE", "CGPA", "GATE", "MBA", "MSc", "PhD"):
            assert degree_term not in missing
        assert {"Grafana", "Prometheus", "Airflow", "gRPC", "OAuth2"}.issubset(set(missing))

        ats = AtsScorer.score(aarav_resume, jd_text)
        recs = RecommendationEngine.generate(
            resume=ResumeParseResponse(
                full_name="Aarav Sharma",
                skills=["Docker", "FastAPI", "Git", "PostgreSQL", "Python", "REST API", "SQL"],
                raw_text=aarav_resume,
            ),
            job=JobParseResponse(
                required_skills=["Docker", "FastAPI", "Git", "PostgreSQL", "Python", "SQL"],
                preferred_skills=["gRPC", "OAuth2"],
            ),
            ats_score=ats,
            semantic_score=72.0,
            skill_gap=SkillGapDetail(
                matching=["Docker", "FastAPI", "Git", "PostgreSQL", "Python", "SQL"],
                missing=[],
                additional=["REST API"],
                match_rate=1.0,
            ),
            preferred_skills=PreferredSkillsDetail(
                preferred_skills=["gRPC", "OAuth2"],
                matching=[],
                missing=["gRPC", "OAuth2"],
            ),
            job_text=jd_text,
        )
        joined_recs = " ".join(recs)
        assert "BCA" not in joined_recs
        assert "MCA" not in joined_recs
        assert "Grafana" in joined_recs
        assert "Prometheus" in joined_recs
        assert "Airflow" in joined_recs

    def test_summary_section_heading_regex_anchoring(self):
        for valid_heading in ("Summary", "Professional Summary", "Profile", "About Me"):
            assert "summary" in AtsScorer.detected_standard_sections(valid_heading), (
                f"Expected {valid_heading!r} to be detected as 'summary'"
            )

        for invalid_heading in ("Profile Details", "Summary of Projects"):
            assert "summary" not in AtsScorer.detected_standard_sections(invalid_heading), (
                f"Expected {invalid_heading!r} NOT to be detected as 'summary'"
            )

    def test_batch_a_non_tech_business_hr_location_acronyms_filtered(self):
        resume_text = "Python backend engineer with FastAPI and Docker."
        jd_text = (
            "Role: SDE-1 (WFH / Hybrid, BLR / NCR, 12 LPA CTC, APAC shift, PTO, ESOPs, KPIs, OKRs, NDA, B2B).\n"
            "Required Stack: Python, FastAPI, Docker, Grafana, gRPC."
        )
        missing = AtsScorer.missing_technical_keywords(resume_text, jd_text, limit=10)
        assert {"Grafana", "gRPC"}.issubset(set(missing))
        for non_tech in ("SDE", "WFH", "BLR", "NCR", "LPA", "CTC", "APAC", "PTO", "ESOPs", "KPIs", "OKRs", "NDA", "B2B"):
            assert non_tech not in missing

    def test_batch_a_plural_normalization_caches_processes_series_species(self):
        assert AtsScorer._normalize_keyword_token("caches") == "cache"
        assert AtsScorer._normalize_keyword_token("processes") == "process"
        assert AtsScorer._normalize_keyword_token("series") == "series"
        assert AtsScorer._normalize_keyword_token("species") == "species"
        assert (
            AtsScorer._keyword_match_score(
                "Redis cache, background process, series, species",
                "caches, processes, series, species",
            )
            == 100
        )

    def test_batch_a_keyword_alias_equivalence(self):
        assert AtsScorer._keyword_match_score("Built with Vue", "Vue.js required") == 100
        assert AtsScorer._keyword_match_score("Express API", "Express.js service") == 50
        assert AtsScorer._keyword_match_score("Express backend", "Express.js backend") == 100
        assert AtsScorer._keyword_match_score(
            "Postgres, K8s, NLP",
            "PostgreSQL, Kubernetes, Natural Language Processing",
        ) == 100

    def test_batch_a_inline_key_skills_and_soft_skills_isolation(self):
        detected_key = AtsScorer.detected_standard_sections("KEY SKILLS: Python, Docker")
        assert "skills" in detected_key

        soft_only = "\n".join(
            [
                "PROFESSIONAL SUMMARY",
                "Backend engineer.",
                "SOFT SKILLS",
                "Teamwork, Communication, Leadership",
                "EDUCATION",
                "B.Tech CS",
            ]
        )
        detected_soft = AtsScorer.detected_standard_sections(soft_only)
        assert "skills" not in detected_soft
        assert {"summary", "education"}.issubset(detected_soft)

    def test_batch_b_jd_experience_phrasing_and_year_ranges(self):
        fresher_resume = "\n".join(
            [
                "PROFESSIONAL SUMMARY",
                "Computer Science graduate.",
                "EDUCATION",
                "B.Tech, 2022–2026",
                "TECHNICAL SKILLS",
                "Python, FastAPI, PostgreSQL",
                "PROJECTS",
                "• Built ResumeIQ API",
            ]
        )
        experienced_jds = [
            "Experience: 3+ years building Python APIs",
            "3+ years in backend engineering with Python and SQL",
            "2 years of relevant experience in web services",
            "1-3 years of experience building scalable REST APIs",
            "Minimum 2 years of experience with FastAPI and Docker",
        ]
        for jd in experienced_jds:
            score, missing = AtsScorer.evaluate_sections(fresher_resume, jd)
            assert score == 80, f"JD {jd!r} should evaluate Experience (expected 80, got {score})"
            assert missing == ["Experience"], f"JD {jd!r} missing={missing}"

        # Entry-level 0-2 year range remains fresher-compatible
        entry_score, entry_missing = AtsScorer.evaluate_sections(
            fresher_resume,
            "0-2 years of experience in Python development (fresher welcome).",
        )
        assert entry_score == 100
        assert entry_missing == []

    def test_batch_b_experience_heading_variants_and_fresher_evidence_precision(self):
        for heading in (
            "Work History",
            "Career History",
            "Professional Background",
            "Experience",
            "Employment History",
        ):
            assert "experience" in AtsScorer.detected_standard_sections(
                f"{heading}\nBackend Engineer at Acme"
            ), f"Expected {heading!r} to be detected as 'experience'"

        # Older experienced candidate mentioning Bachelor or Graduate WITHOUT Experience heading
        # must NOT be falsely classified as a fresher (even against unclear JD)
        older_grad_resume = "\n".join(
            [
                "PROFESSIONAL SUMMARY",
                "Backend systems developer.",
                "EDUCATION",
                "Bachelor of Science in Computer Science, State University, 2016",
                "TECHNICAL SKILLS",
                "Python, FastAPI, Docker",
                "PROJECTS",
                "• High-throughput billing service",
            ]
        )
        score_old, missing_old = AtsScorer.evaluate_sections(older_grad_resume, "Python Developer")
        assert score_old == 80
        assert missing_old == ["Experience"]

        # Bare "Graduate" / "Bachelor" with NO graduation year and NO student/fresher cue
        # must NOT infer fresher status without concrete evidence
        no_date_resume = "\n".join(
            [
                "PROFESSIONAL SUMMARY",
                "Software graduate proficient in Python.",
                "EDUCATION",
                "Bachelor of Technology",
                "TECHNICAL SKILLS",
                "Python, SQL",
                "PROJECTS",
                "• Built REST API",
            ]
        )
        score_nodate, missing_nodate = AtsScorer.evaluate_sections(no_date_resume, "Python Developer")
        assert score_nodate == 80
        assert missing_nodate == ["Experience"]

        # Explicit student/fresher cues OR recent graduation (2024+) preserve fresher classification
        student_resume = "\n".join(
            [
                "PROFESSIONAL SUMMARY",
                "Undergraduate Computer Science student with CGPA 8.7.",
                "EDUCATION",
                "B.Tech CS",
                "TECHNICAL SKILLS",
                "Python, SQL",
                "PROJECTS",
                "• Built ResumeIQ",
            ]
        )
        score_student, missing_student = AtsScorer.evaluate_sections(student_resume, "")
        assert score_student == 100
        assert missing_student == []

    def test_batch_c_numbered_headings_excluded_and_metric_bullets_counted(self):
        numbered_headings = "\n".join(
            [
                "1. Summary",
                "2. Experience",
                "3. Education",
                "4. Skills",
                "5. Projects",
            ]
        )
        assert AtsScorer._count_bullet_lines(numbered_headings) == 0
        assert AtsScorer._format_score(numbered_headings) == 0

        metric_bullets = "\n".join(
            [
                "1. 40% latency reduction",
                "2. 50k RPS handled",
                "3. 99.9% uptime achieved",
                "4. Reduced p95 latency by 120ms",
                "5. Zero-downtime PostgreSQL migration",
            ]
        )
        assert AtsScorer._count_bullet_lines(metric_bullets) == 5
        assert AtsScorer._format_score(metric_bullets) == 40

        years_only = "2022. Graduated\n2026. Completed project"
        assert AtsScorer._count_bullet_lines(years_only) == 0

    def test_batch_c_length_score_unicode_and_hyphenated_technical_tokens(self):
        from app.services.ats_scorer import _LENGTH_WORD_RE

        assert AtsScorer._length_score("") == 0
        assert _LENGTH_WORD_RE.findall("José García François Müller") == [
            "José",
            "García",
            "François",
            "Müller",
        ]
        # Dotted and hyphenated terms stay 1 token each instead of splitting into 2+
        tokens = _LENGTH_WORD_RE.findall("Node.js scikit-learn CI/CD C++ 2022–2026")
        assert tokens == ["Node.js", "scikit-learn", "CI/CD", "C++", "2022–2026"]

        hyphenated_resume = " ".join(["scikit-learn"] * 150)
        assert AtsScorer._length_score(hyphenated_resume) == 50

        standard_300 = " ".join(["Python"] * 300)
        assert AtsScorer._length_score(standard_300) == 100
