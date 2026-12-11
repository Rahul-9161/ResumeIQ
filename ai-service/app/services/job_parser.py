"""
Job description parser — extracts required/preferred skills and job metadata.

Design
------
The parser splits the JD into labelled segments (required, preferred, other)
by detecting section header lines that match REQUIRED_HEADER_RE or
PREFERRED_HEADER_RE.  Skill extraction per segment uses the shared
`extract_skills` from app.constants, so technical casing (C, C++, .NET …)
is handled consistently.

Classification rules:
  - Skills in a "required" or "other" segment → required_skills
  - Skills ONLY in a "preferred" segment → preferred_skills
  - If a skill appears in both required and preferred → required_skills (conservative)
  - If the JD has no section headers → all skills go to required_skills
"""

import logging
import re
from typing import List, Optional

from app.constants import extract_certifications, extract_skills
from app.schemas.parse import JobParseResponse

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Experience pattern
# ---------------------------------------------------------------------------
EXPERIENCE_RE = re.compile(
    r"(\d+)\+?\s*[-–]?\s*(\d+)?\s*years?\s*(?:of\s+)?(?:experience|exp\.?)?",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Job title patterns
# ---------------------------------------------------------------------------
EXPLICIT_TITLE_RE = re.compile(
    r"^(?:job\s+title|position|role|title)\s*[:\-–]\s*(.+)$",
    re.IGNORECASE,
)
ROLE_KEYWORD_RE = re.compile(
    r"\b(?:engineer|developer|architect|scientist|analyst|manager|lead|"
    r"director|administrator|specialist|consultant|designer|intern|"
    r"devops|sre|programmer|researcher)\b",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Education requirement patterns
# ---------------------------------------------------------------------------
EDUCATION_REQ_RE = re.compile(
    r"\b(?:"
    r"(?:Bachelor(?:'?s)?|Master(?:'?s)?|Associate(?:'?s)?|Doctorate|Ph\.?D\.?|"
    r"B\.?S\.?|M\.?S\.?|B\.?A\.?|M\.?A\.?|MBA|B\.?Tech|M\.?Tech|B\.?E\.?|M\.?E\.?)"
    r"(?:\s+(?:degree|or\s+(?:higher|equivalent|Master(?:'?s)?)))?"
    r"(?:\s+in\s+[A-Za-z][A-Za-z\s,&/]{2,50}?(?=\s+(?:and|or|with)\b|[.,;\n]|$))?"
    r")\b",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Section header patterns
# A "header line" is a short line (≤ 80 chars) that matches one of these.
# ---------------------------------------------------------------------------
REQUIRED_HEADER_RE = re.compile(
    r"""^(?:
        requirements?
        |required(?:\s+(?:skills?|qualifications?|experience))?
        |must[\s\-]?have
        |what\s+you(?:\'ll)?\s+(?:need|bring|have)
        |essential(?:\s+(?:skills?|qualifications?|experience))?
        |minimum\s+qualifications?
        |basic\s+qualifications?
        |key\s+(?:requirements?|qualifications?)
        |you\s+(?:will|must|should)\s+have
        |we(?:\'re)?\s+looking\s+for
    )\s*:?\s*$""",
    re.IGNORECASE | re.VERBOSE,
)

PREFERRED_HEADER_RE = re.compile(
    r"""^(?:
        preferred(?:\s+(?:skills?|qualifications?|experience))?
        |nice[\s\-]?to[\s\-]?have
        |bonus\s*(?:points?)?
        |desirable(?:\s+(?:skills?|qualifications?))?
        |additional(?:\s+(?:skills?|qualifications?|experience))?
        |plus(?:es?)?
        |good\s+to\s+have
        |would\s+be\s+(?:a\s+)?(?:plus|bonus|advantage)
    )\s*:?\s*$""",
    re.IGNORECASE | re.VERBOSE,
)

# ---------------------------------------------------------------------------
# Employment type
# ---------------------------------------------------------------------------
EMPLOYMENT_TYPE_RE = re.compile(
    r"\b(full[\s\-]?time|part[\s\-]?time|contract|freelance|temporary|"
    r"internship|remote|hybrid|on[\s\-]?site|in[\s\-]?person)\b",
    re.IGNORECASE,
)
_EMPLOYMENT_CANONICAL: dict[str, str] = {
    "fulltime": "Full-time", "full-time": "Full-time", "full time": "Full-time",
    "parttime": "Part-time", "part-time": "Part-time", "part time": "Part-time",
    "contract": "Contract",
    "freelance": "Freelance",
    "temporary": "Temporary",
    "internship": "Internship",
    "remote": "Remote",
    "hybrid": "Hybrid",
    "onsite": "On-site", "on-site": "On-site", "on site": "On-site",
    "inperson": "On-site", "in-person": "On-site", "in person": "On-site",
}

# ---------------------------------------------------------------------------
# Experience level
# ---------------------------------------------------------------------------
LEVEL_RE = re.compile(
    r"\b(entry[\s\-]?level|junior|mid[\s\-]?level|mid[\s\-]?senior|"
    r"senior|lead|principal|staff|director|head\s+of|vp\s+of|"
    r"associate|graduate)\b",
    re.IGNORECASE,
)
_LEVEL_CANONICAL: dict[str, str] = {
    "entrylevel": "Entry-level", "entry-level": "Entry-level", "entry level": "Entry-level",
    "junior": "Junior",
    "midlevel": "Mid-level", "mid-level": "Mid-level", "mid level": "Mid-level",
    "midsenior": "Mid-Senior", "mid-senior": "Mid-Senior", "mid senior": "Mid-Senior",
    "senior": "Senior",
    "lead": "Lead",
    "principal": "Principal",
    "staff": "Staff",
    "director": "Director",
    "head of": "Director",
    "vp of": "VP",
    "associate": "Associate",
    "graduate": "Entry-level",
}


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _classify_segments(text: str) -> dict[str, str]:
    """
    Split *text* into labelled segments: "required", "preferred", "other".

    Returns a dict mapping label → concatenated text for that label.
    If no section headers are detected, everything goes into "other".
    """
    segments: dict[str, List[str]] = {
        "required": [],
        "preferred": [],
        "other": [],
    }
    current_label = "other"

    for line in text.splitlines():
        stripped = line.strip()
        if len(stripped) <= 80:
            if REQUIRED_HEADER_RE.match(stripped):
                current_label = "required"
                continue
            if PREFERRED_HEADER_RE.match(stripped):
                current_label = "preferred"
                continue
        segments[current_label].append(line)

    return {label: "\n".join(lines) for label, lines in segments.items()}


# ---------------------------------------------------------------------------
# JobParser
# ---------------------------------------------------------------------------

class JobParser:
    """Heuristic-based job description parser."""

    @staticmethod
    def parse(text: str, title: Optional[str] = None) -> JobParseResponse:
        segments = _classify_segments(text)

        required_text = segments["required"] + "\n" + segments["other"]
        preferred_text = segments["preferred"]

        required_raw = extract_skills(required_text)
        preferred_raw = extract_skills(preferred_text)

        # Skills that appear in required stay in required only
        required_set = set(required_raw)
        preferred_only = [s for s in preferred_raw if s not in required_set]

        return JobParseResponse(
            job_title=JobParser._extract_job_title(text, title),
            required_skills=required_raw,
            preferred_skills=preferred_only,
            certifications=JobParser._extract_certifications(text),
            experience_level=JobParser._extract_experience_level(text),
            experience_years=JobParser._extract_experience_years(text),
            education_requirements=JobParser._extract_education_requirements(text),
            employment_type=JobParser._extract_employment_type(text),
        )

    @staticmethod
    def _extract_job_title(text: str, explicit_title: Optional[str] = None) -> Optional[str]:
        """Use caller-provided title when given; otherwise extract from header lines."""
        if explicit_title and explicit_title.strip():
            return explicit_title.strip()

        lines = [line.strip() for line in text.splitlines() if line.strip()][:5]
        for line in lines:
            explicit = EXPLICIT_TITLE_RE.match(line)
            if explicit:
                cleaned = re.sub(r"\s*\([^)]*\)\s*$", "", explicit.group(1)).strip(" :-–|")
                if cleaned:
                    return cleaned

        # Fallback: first short header line containing a known role keyword
        # (excludes sentences like "We are hiring..." and section headers)
        for line in lines[:2]:
            if len(line) <= 80 and not line.endswith("."):
                if REQUIRED_HEADER_RE.match(line) or PREFERRED_HEADER_RE.match(line):
                    continue
                if ROLE_KEYWORD_RE.search(line) and not re.match(
                    r"^(?:about|we\s+are|our\s+team|company|overview)\b",
                    line,
                    re.IGNORECASE,
                ):
                    cleaned = re.sub(r"\s*\([^)]*\)\s*$", "", line).strip(" :-–|")
                    if cleaned:
                        return cleaned

        return None

    @staticmethod
    def _extract_experience_years(text: str) -> Optional[int]:
        """Return the highest year count mentioned (most demanding requirement)."""
        matches = EXPERIENCE_RE.findall(text)
        if not matches:
            return None
        # matches are tuples (lower, upper) where upper may be ''
        years = [int(m[0]) for m in matches if m[0].isdigit()]
        return max(years) if years else None

    @staticmethod
    def _extract_education_requirements(text: str) -> List[str]:
        """Extract degree/education requirement phrases without fabricating."""
        matches = EDUCATION_REQ_RE.findall(text)
        seen: set[str] = set()
        result: List[str] = []
        for match in matches:
            cleaned = re.sub(r"\s+", " ", match).strip(" .,:;")
            if cleaned and cleaned.lower() not in seen:
                seen.add(cleaned.lower())
                result.append(cleaned)
        return result

    @staticmethod
    def _extract_certifications(text: str) -> List[str]:
        return extract_certifications(text)

    @staticmethod
    def _extract_employment_type(text: str) -> Optional[str]:
        m = EMPLOYMENT_TYPE_RE.search(text)
        if not m:
            return None
        raw = re.sub(r"\s+", " ", m.group(0)).strip().lower().replace(" ", "")
        return _EMPLOYMENT_CANONICAL.get(raw) or _EMPLOYMENT_CANONICAL.get(
            m.group(0).strip().lower()
        )

    @staticmethod
    def _extract_experience_level(text: str) -> Optional[str]:
        # Check job title line first (usually first 3 lines), then body
        lines = text.splitlines()
        candidates = lines[:3] + lines[3:]
        for line in candidates:
            m = LEVEL_RE.search(line)
            if m:
                raw = re.sub(r"\s+", " ", m.group(0)).strip().lower().replace(" ", "")
                result = _LEVEL_CANONICAL.get(raw) or _LEVEL_CANONICAL.get(
                    m.group(0).strip().lower()
                )
                if result:
                    return result
        return None
