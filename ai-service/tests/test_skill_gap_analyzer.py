"""
Unit tests for SkillGapAnalyzer.

These tests cover:
- Perfect match
- Partial match
- Empty job requirements (edge case)
- Empty resume skills (edge case)
- Both empty
- Case-insensitive matching
- Original casing preserved in output
- Technical term casing: C#, .NET, Go, R (Group A requirement)
- Duplicate skills deduplicated
- Output lists are sorted (deterministic)
- match_rate precision

No external dependencies are required — all pydantic models are lightweight.
"""

import pytest

from app.services.skill_gap_analyzer import SkillGapAnalyzer

# ─── Helper ───────────────────────────────────────────────────────────────────

def analyze(resume: list[str], job: list[str]):
    return SkillGapAnalyzer.analyze(resume, job)


# ─── Core behaviour ───────────────────────────────────────────────────────────

class TestPerfectMatch:
    def test_all_skills_matched(self):
        result = analyze(["Python", "Docker"], ["Python", "Docker"])
        assert result.matching == ["Docker", "Python"]
        assert result.missing == []
        assert result.additional == []
        assert result.match_rate == 1.0

    def test_match_rate_is_one(self):
        result = analyze(["Java", "Spring"], ["Java", "Spring"])
        assert result.match_rate == 1.0


class TestPartialMatch:
    def test_one_missing(self):
        result = analyze(["Python"], ["Python", "Docker"])
        assert "Docker" in result.missing
        assert "Python" in result.matching
        assert result.match_rate == 0.5

    def test_one_additional(self):
        result = analyze(["Python", "FastAPI"], ["Python"])
        assert "FastAPI" in result.additional
        assert result.missing == []
        assert result.match_rate == 1.0

    def test_match_rate_precision(self):
        # 1 of 3 job skills matched → 0.3333
        result = analyze(["Python"], ["Python", "Docker", "Kubernetes"])
        assert result.match_rate == pytest.approx(0.3333, abs=1e-4)


class TestNoOverlap:
    def test_no_common_skills(self):
        result = analyze(["Gardening", "Cooking"], ["Python", "Docker"])
        assert result.matching == []
        assert result.missing == ["Docker", "Python"]
        assert result.additional == ["Cooking", "Gardening"]
        assert result.match_rate == 0.0


# ─── Edge cases ───────────────────────────────────────────────────────────────

class TestEmptyInputs:
    def test_empty_job_skills_returns_zero_rate(self):
        """When job requirements are unknown, match_rate must be 0.0 not 1.0."""
        result = analyze(["Python", "Docker"], [])
        assert result.match_rate == 0.0
        assert result.matching == []
        assert result.missing == []
        # resume skills go to 'additional'
        assert set(result.additional) == {"Python", "Docker"}

    def test_empty_resume_skills(self):
        """Candidate has no skills → all job skills are missing."""
        result = analyze([], ["Python", "Docker"])
        assert result.matching == []
        assert set(result.missing) == {"Python", "Docker"}
        assert result.additional == []
        assert result.match_rate == 0.0

    def test_both_empty(self):
        result = analyze([], [])
        assert result.matching == []
        assert result.missing == []
        assert result.additional == []
        assert result.match_rate == 0.0

    def test_whitespace_only_skills_ignored(self):
        """Skills that are blank after stripping must be silently dropped."""
        result = analyze(["  ", "", "Python"], ["Python", "   "])
        assert result.matching == ["Python"]
        assert result.missing == []
        assert result.match_rate == 1.0


# ─── Case-insensitive matching ────────────────────────────────────────────────

class TestCaseInsensitivity:
    def test_different_cases_match(self):
        result = analyze(["python"], ["Python"])
        assert len(result.matching) == 1
        assert result.missing == []

    def test_all_caps_matches_lower(self):
        result = analyze(["DOCKER"], ["docker"])
        assert len(result.matching) == 1

    def test_mixed_case_matches(self):
        result = analyze(["FastAPI"], ["fastapi"])
        assert len(result.matching) == 1


# ─── Technical term casing preserved ─────────────────────────────────────────

class TestTechnicalTermCasingPreserved:
    """
    Requirement: technical terms like C#, .NET, Go, R must keep their casing
    in output even though comparison is case-insensitive.

    Convention: job casing is used for 'matching' and 'missing';
                resume casing is used for 'additional'.
    """

    def test_dotnet_casing_preserved_in_matching(self):
        result = analyze([".net"], [".NET"])
        # Job's ".NET" casing must appear in matching
        assert ".NET" in result.matching

    def test_csharp_casing_preserved_in_missing(self):
        result = analyze(["Python"], ["C#", "Python"])
        assert "C#" in result.missing

    def test_go_preserved(self):
        result = analyze(["Go"], ["go"])
        # job casing "go" used for matching
        assert "go" in result.matching

    def test_r_language_preserved(self):
        """Single-character skill 'R' must not be lost."""
        result = analyze(["R"], ["R", "Python"])
        assert "R" in result.matching

    def test_additional_uses_resume_casing(self):
        """Skills in resume but not in job → resume's casing preserved."""
        result = analyze(["C#", "Go"], ["Python"])
        assert "C#" in result.additional
        assert "Go" in result.additional


# ─── Deduplication ────────────────────────────────────────────────────────────

class TestDeduplication:
    def test_duplicate_resume_skills_deduplicated(self):
        result = analyze(["Python", "Python", "python"], ["Python"])
        assert len(result.matching) == 1

    def test_duplicate_job_skills_deduplicated(self):
        result = analyze(["Python"], ["Python", "Python"])
        assert result.match_rate == 1.0
        assert len(result.matching) == 1


# ─── Output ordering ──────────────────────────────────────────────────────────

class TestOutputOrdering:
    def test_matching_is_sorted(self):
        result = analyze(["Zebra", "Apple", "Mango"], ["Apple", "Mango", "Zebra"])
        assert result.matching == sorted(result.matching)

    def test_missing_is_sorted(self):
        result = analyze([], ["Zebra", "Apple", "Mango"])
        assert result.missing == sorted(result.missing)

    def test_additional_is_sorted(self):
        result = analyze(["Zebra", "Apple", "Mango"], [])
        assert result.additional == sorted(result.additional)


class TestLegacyCompatibility:
    def test_legacy_analyze_preserves_non_required_skills_in_additional(self):
        """Legacy SkillGapAnalyzer.analyze() retains additional = resume - required."""
        resume_skills = ["Python", "FastAPI", "Docker", "Redis", "Flask"]
        required_skills = ["Python", "FastAPI"]
        result = analyze(resume_skills, required_skills)
        assert result.matching == ["FastAPI", "Python"]
        assert result.missing == []
        assert result.additional == ["Docker", "Flask", "Redis"]
        assert result.match_rate == 1.0


