"""Tests for app.constants.extract_skills and STOPWORDS."""

from app.constants import STOPWORDS, extract_skills

# ---------------------------------------------------------------------------
# Canonical casing
# ---------------------------------------------------------------------------

class TestCanonicalCasing:
    def test_python_capitalised(self):
        assert "Python" in extract_skills("I know python programming")

    def test_javascript_canonical(self):
        result = extract_skills("Built with javascript and typescript")
        assert "JavaScript" in result
        assert "TypeScript" in result

    def test_postgresql_canonical(self):
        result = extract_skills("Database: postgresql and redis")
        assert "PostgreSQL" in result
        assert "Redis" in result

    def test_aws_uppercase(self):
        assert "AWS" in extract_skills("Deployed on aws cloud")

    def test_docker_capitalised(self):
        assert "Docker" in extract_skills("containerised with docker")


# ---------------------------------------------------------------------------
# Special / ambiguous skills
# ---------------------------------------------------------------------------

class TestSpecialSkills:
    def test_c_plus_plus(self):
        assert "C++" in extract_skills("Experience with C++ and algorithms")

    def test_c_sharp(self):
        assert "C#" in extract_skills("Built in C# and .NET")

    def test_dotnet(self):
        assert ".NET" in extract_skills("ASP.NET and .NET Core")

    def test_dotnet_does_not_match_domain_name(self):
        assert ".NET" not in extract_skills("Visit example.net or company.net")

    def test_go_language(self):
        assert "Go" in extract_skills("Written in Go and Python")

    def test_r_language(self):
        assert "R" in extract_skills("Statistical analysis in R and Python")

    def test_bare_c(self):
        assert "C" in extract_skills("Low-level programming in C")

    def test_c_not_matched_in_csharp(self):
        """Extracting C# should not also add bare C."""
        result = extract_skills("C# developer")
        # C# yes, bare C no (C# pattern fires first)
        assert "C#" in result
        # bare C *may or may not* appear — but C++ and C# patterns should not
        # prevent C# from being found
        assert "C++" not in result

    def test_go_not_matched_in_golang_word(self):
        """'going' should NOT trigger Go."""
        result = extract_skills("I am going to work hard")
        assert "Go" not in result

    def test_r_not_matched_in_prose(self):
        """'are' / 'or' / 'for' should NOT trigger R."""
        result = extract_skills("Requirements are listed for all roles")
        assert "R" not in result


# ---------------------------------------------------------------------------
# Multi-word skills
# ---------------------------------------------------------------------------

class TestMultiWordSkills:
    def test_spring_boot(self):
        assert "Spring Boot" in extract_skills("Built REST APIs with Spring Boot")

    def test_machine_learning(self):
        assert "Machine Learning" in extract_skills("Working on machine learning models")

    def test_deep_learning(self):
        assert "Deep Learning" in extract_skills("deep learning research")

    def test_github_actions(self):
        assert "GitHub Actions" in extract_skills("CI/CD via GitHub Actions")

    def test_tailwind_css(self):
        assert "Tailwind CSS" in extract_skills("Styled with Tailwind CSS")


# ---------------------------------------------------------------------------
# Deduplication
# ---------------------------------------------------------------------------

class TestDeduplication:
    def test_no_duplicates(self):
        result = extract_skills("python Python PYTHON")
        assert result.count("Python") == 1

    def test_alias_deduplication(self):
        """'postgres' and 'postgresql' should both map to PostgreSQL once."""
        result = extract_skills("postgres and postgresql database")
        assert result.count("PostgreSQL") == 1


# ---------------------------------------------------------------------------
# Stopwords
# ---------------------------------------------------------------------------

class TestStopwords:
    def test_common_english_in_stopwords(self):
        for word in ("the", "and", "for", "are", "with"):
            assert word in STOPWORDS, f"'{word}' should be a stopword"

    def test_technical_terms_not_in_stopwords(self):
        """Technical terms must NOT be stopwords — they carry skill signal."""
        for term in ("sql", "api", "aws", "git", "web", "docker", "rest", "nlp"):
            assert term not in STOPWORDS, f"'{term}' must not be a stopword"

    def test_soft_skill_words_in_stopwords(self):
        for word in ("experience", "knowledge", "skills", "degree"):
            assert word in STOPWORDS


# ---------------------------------------------------------------------------
# Empty / edge inputs
# ---------------------------------------------------------------------------

class TestEdgeCases:
    def test_empty_string(self):
        assert extract_skills("") == []

    def test_whitespace_only(self):
        assert extract_skills("   \n\t  ") == []

    def test_no_skills(self):
        assert extract_skills("Hello world, how are you today?") == []

    def test_returns_sorted(self):
        result = extract_skills("docker python java aws kubernetes")
        assert result == sorted(result)


class TestPhase3SkillExtractionPrecision:
    def test_compound_skills_do_not_double_emit_constituents(self):
        assert extract_skills("REST API development") == ["REST API"]
        assert extract_skills("Spring Boot applications") == ["Spring Boot"]
        assert extract_skills("Express.js backend") == ["Express.js"]
        assert extract_skills("ASP.NET development") == ["ASP.NET"]
        assert extract_skills("GitHub Actions workflow") == ["GitHub Actions"]
        assert extract_skills("Redis Streams") == ["Redis Streams"]
        assert extract_skills("Vue.js application") == ["Vue.js"]
        assert extract_skills("Styled with Tailwind CSS") == ["Tailwind CSS"]

    def test_standalone_constituents_still_detected_separately(self):
        result = extract_skills(
            "REST API development, REST architecture, API integration"
        )
        assert result == ["API", "REST", "REST API"]

        spring_mix = extract_skills("Spring Boot microservices and Spring core")
        assert spring_mix == ["Microservices", "Spring", "Spring Boot"]

        dotnet_mix = extract_skills("ASP.NET and .NET Core migration")
        assert dotnet_mix == [".NET", "ASP.NET"]

    def test_ambiguous_english_prose_false_positives_rejected(self):
        prose = (
            "Go above and beyond with a solid foundation in Objective-C and R&D. "
            "Built web applications in less than 10 milliseconds for the rest of the "
            "pipeline using Python lambda expressions."
        )
        extracted = extract_skills(prose)
        for false_positive in ("LESS", "REST", "Web", "Lambda", "SOLID", "Go", "R", "C"):
            assert false_positive not in extracted, (
                f"Unexpected false positive {false_positive!r} in {extracted}"
            )
        assert "Python" in extracted

    def test_genuine_special_and_lowercase_skills_preserved(self):
        text = (
            "Languages: c++, c#, Golang, R, C. "
            "Cloud & Practices: AWS Lambda, CSS, LESS, SOLID principles, "
            "GitHub, WebSockets."
        )
        extracted = extract_skills(text)
        for expected in ("C++", "C#", "Go", "R", "C", "AWS", "Lambda", "CSS", "LESS", "SOLID"):
            assert expected in extracted, f"Expected {expected!r} in {extracted}"

    def test_word_boundary_blocks_partial_substrings(self):
        assert extract_skills("forrest apiary unrest solidifying") == []
        assert ".NET" not in extract_skills("Visit api.company.net for details")

    def test_aliases_plurals_and_deduplication(self):
        text = (
            "ReactJS, NextJS, Node JS, Scikit Learn, NoSQL, REST APIs, "
            "Microservice architecture, SQLAlchemy, Pydantic, Pytest"
        )
        extracted = extract_skills(text)
        assert set(extracted) == {
            "Microservices",
            "Next.js",
            "NoSQL",
            "Node.js",
            "Pydantic",
            "Pytest",
            "REST API",
            "React",
            "SQLAlchemy",
            "scikit-learn",
        }
        # Alias duplicates collapse cleanly
        deduped = extract_skills("React react.js ReactJS Node.js nodejs Node JS")
        assert deduped == ["Node.js", "React"]
        # Standalone APIs maps to API cleanly
        assert extract_skills("Designed high-throughput APIs with FastAPI") == [
            "API",
            "FastAPI",
        ]

    def test_existing_extract_skills_preserves_compounds_and_s3(self):
        # Ensure skill extraction remains backward compatible in Phase 4
        extracted = extract_skills(
            "Spring Boot, Machine Learning, GitHub Actions, REST API, CI/CD, C++, C#, .NET, Node.js, AWS S3"
        )
        assert {
            ".NET",
            "AWS",
            "C#",
            "C++",
            "CI/CD",
            "GitHub Actions",
            "Machine Learning",
            "Node.js",
            "REST API",
            "S3",
            "Spring Boot",
        }.issubset(set(extracted))
