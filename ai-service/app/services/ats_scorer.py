"""
ATS scoring algorithm — keyword, format, and section scoring.

Scoring methodology
-------------------
The final score is a weighted sum of four independent sub-scores, each
normalised to [0, 100]:

  Sub-score            Weight   What it measures
  ─────────────────── ──────   ────────────────────────────────────────────
  Keyword match         40 %   Overlap between meaningful words in the
                                resume and the job description.
  Section presence      25 %   Coverage of standard resume sections
                                (Experience, Education, Skills, etc.).
  Format compliance     20 %   Use of bullet points and document length,
                                indicating ATS-parseable structure.
  Length / readability  15 %   Word count relative to the ideal 300–900
                                word range.

Keyword match — stopword handling
----------------------------------
Common English words (articles, prepositions, generic verbs) are removed
before computing overlap so that "the", "and", "work", etc. do not inflate
the score.  STOPWORDS deliberately excludes technical terms (sql, api, aws,
git, docker …) so those are still counted.

Limitation: the keyword regex `\\b\\w{3,}\\b` captures tokens of 3+ chars.
Single/two-character technical skills such as C, C++, C#, R, Go, and .NET
are not captured here.  Their semantic proximity is covered by the semantic
similarity score computed separately in `SemanticMatcher`.

Normalisation guarantee
-----------------------
Every sub-score is capped at 100 before the weighted sum.  The weighted sum
itself is additionally capped at 100, so the total score is always in [0, 100].
"""

import logging
import re

from app.constants import STOPWORDS
from app.schemas.analyze import AtsScoreDetail

logger = logging.getLogger(__name__)

SECTION_HEADERS = [
    "experience",
    "education",
    "skills",
    "summary",
    "objective",
    "projects",
]
_SECTION_HEADING_PATTERNS: dict[str, re.Pattern[str]] = {
    "experience": re.compile(
        r"^(?:work\s+|professional\s+)?(?:experience|employment(?:\s+history)?|internships?(?:\s+experience)?)$",
        re.IGNORECASE,
    ),
    "education": re.compile(
        r"^(?:education(?:al)?(?:\s+background)?|academic\s+background|qualifications?)$",
        re.IGNORECASE,
    ),
    "skills": re.compile(
        r"^(?:(?:technical|soft|key)\s+skills?|skills?(?:\s+[&+]\s+technologies?)?|core\s+competenc(?:y|ies)|technical\s+(?:proficiencies|competencies)|expertise)$",
        re.IGNORECASE,
    ),
    "summary": re.compile(
        r"^(?:(?:professional\s+)?summary|profile|about(?:\s+me)?)$",
        re.IGNORECASE,
    ),
    "objective": re.compile(r"^(?:career\s+)?objective$", re.IGNORECASE),
    "projects": re.compile(
        r"^(?:(?:personal|side|academic|key)\s+)?projects?(?:\s+(?:experience|[&+]\s+achievements?))?$",
        re.IGNORECASE,
    ),
}
_HEADING_PREFIX_RE = re.compile(r"^(?:#{1,6}\s+|\d+[.)]\s+|[•\-\*]\s+)+")
BULLET_RE = re.compile(
    r"^[ \t]*(?:\(cid:127\)|[\x7f\u2022\u25cf\u25cb\u25e6\u25aa\u25ab\u2023\u2219\u2043\uf0b7\uf0a7\uf0d8\uf076\uf0fc]|[-*](?![-*]))(?=\s*\S)",
    re.MULTILINE,
)


class AtsScorer:
    """
    Composite ATS scorer with configurable sub-score weights.

    Weights:
      - Keyword match:      40 %
      - Section presence:   25 %
      - Format compliance:  20 %
      - Length/readability: 15 %
    """

    KEYWORD_WEIGHT = 0.40
    SECTION_WEIGHT = 0.25
    FORMAT_WEIGHT = 0.20
    LENGTH_WEIGHT = 0.15

    @staticmethod
    def score(resume_text: str, job_text: str) -> AtsScoreDetail:
        keyword_score = AtsScorer._keyword_match_score(resume_text, job_text)
        section_score = AtsScorer._section_completeness_score(resume_text)
        format_score = AtsScorer._format_score(resume_text)
        length_score = AtsScorer._length_score(resume_text)

        total = round(
            keyword_score * AtsScorer.KEYWORD_WEIGHT
            + section_score * AtsScorer.SECTION_WEIGHT
            + format_score * AtsScorer.FORMAT_WEIGHT
            + length_score * AtsScorer.LENGTH_WEIGHT
        )

        return AtsScoreDetail(
            total=min(total, 100),
            keyword_match=keyword_score,
            format_score=format_score,
            section_score=section_score,
        )

    @staticmethod
    def _keyword_match_score(resume: str, job: str) -> int:
        """
        Compute keyword overlap after removing stopwords.

        Steps:
          1. Extract all word tokens of 3+ chars (lower-cased).
          2. Remove STOPWORDS from both sets.
          3. Score = |intersection| / |job_keywords| * 100, capped at 100.

        Note: 1-2 char skills (C, R, Go) are not captured here — see module
        docstring for rationale.
        """
        resume_words = set(re.findall(r"\b\w{3,}\b", resume.lower())) - STOPWORDS
        job_words = set(re.findall(r"\b\w{3,}\b", job.lower())) - STOPWORDS
        if not job_words:
            return 0
        matched = resume_words & job_words
        return min(int(len(matched) / len(job_words) * 100), 100)

    @staticmethod
    def _clean_heading_line(line: str) -> str:
        text = line.strip()
        while True:
            updated = _HEADING_PREFIX_RE.sub("", text).strip()
            updated = updated.strip("*_`:~-– ").strip()
            if updated == text:
                return updated
            text = updated

    @staticmethod
    def detected_standard_sections(resume: str) -> set[str]:
        """Return canonical section names detected from resume headings."""
        if not resume or not resume.strip():
            return set()

        detected: set[str] = set()
        non_empty_lines = [ln.strip() for ln in resume.splitlines() if ln.strip()]

        for line in non_empty_lines:
            cleaned = AtsScorer._clean_heading_line(line)
            if not cleaned or len(cleaned) > 60:
                continue
            for canonical, pattern in _SECTION_HEADING_PATTERNS.items():
                if pattern.match(cleaned):
                    detected.add(canonical)

        # Preserve compact single-line keyword inputs like
        # "experience education skills summary objective projects"
        if not detected and len(non_empty_lines) == 1:
            tokens = re.findall(r"[a-z]+", non_empty_lines[0].lower())
            if tokens and all(tok in SECTION_HEADERS for tok in tokens):
                detected.update(tokens)

        return detected

    @staticmethod
    def _section_completeness_score(resume: str) -> int:
        """Return 0–100 based on how many standard section headings are present."""
        detected = AtsScorer.detected_standard_sections(resume)
        return int(len(detected) / len(SECTION_HEADERS) * 100)

    @staticmethod
    def _format_score(resume: str) -> int:
        """
        Score structure and formatting quality.

        Rubric (baseline = 0, not 50):
          Bullet points:
            2+  bullets  → +20
            5+  bullets  → +40  (replaces the +20 band; not additive)
            10+ bullets  → +60  (replaces the +40 band; not additive)
          Document length:
            10+ lines    → +20
            20+ lines    → +40  (replaces the +20 band; not additive)
          Cap: 100

        Rationale for baseline=0: a completely unformatted blob of text
        should not receive any format credit.  The old baseline of 50
        inflated scores for unstructured text.
        """
        bullet_lines = len(BULLET_RE.findall(resume))
        line_count = len(resume.split("\n"))

        # Bullet contribution (mutually exclusive bands)
        if bullet_lines >= 10:
            bullet_score = 60
        elif bullet_lines >= 5:
            bullet_score = 40
        elif bullet_lines >= 2:
            bullet_score = 20
        else:
            bullet_score = 0

        # Length contribution (mutually exclusive bands)
        if line_count >= 20:
            length_score = 40
        elif line_count >= 10:
            length_score = 20
        else:
            length_score = 0

        return min(bullet_score + length_score, 100)

    @staticmethod
    def _length_score(resume: str) -> int:
        """
        Score resume word count relative to the ideal 300–900 word range.

        - In range  [300, 900] → 100
        - Below 300            → linear scale down to 20 at 0 words
        - Above 900            → linear scale down, floor at 50
        """
        word_count = len(resume.split())
        if 300 <= word_count <= 900:
            return 100
        elif word_count < 300:
            return max(int(word_count / 300 * 100), 20)
        else:
            return max(100 - int((word_count - 900) / 10), 50)
