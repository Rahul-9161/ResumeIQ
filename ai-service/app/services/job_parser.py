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
# Candidate header lines are normalised (stripping markdown, bold, bullets,
# and numbering) before matching. Supports standalone and inline `Header: ...`
# lines.
# ---------------------------------------------------------------------------
_REQ_TAIL = r"(?:technical\s+)?(?:skills?|qualifications?|requirements?|experience)"
_PREF_PAREN = r"(?:\s*\(\s*(?:nice[\s\-]?to[\s\-]?have|optional|bonus|plus|preferred)\s*\))?"
_REQ_PAREN = r"(?:\s*\(\s*(?:mandatory|required|essential|must[\s\-]?have)\s*\))?"

REQUIRED_HEADER_RE = re.compile(
    rf"""^(?:
        (?:core|technical|key|essential|minimum|basic|mandatory)\s+{_REQ_TAIL}
        |requirements?
        |required(?:\s+{_REQ_TAIL})?
        |must[\s\-]?have(?:\s+{_REQ_TAIL})?
        |what\s+you(?:'ll|\s+will)?\s+(?:need|bring|have)
        |essential(?:\s+{_REQ_TAIL})?
        |(?:minimum|basic|key|core)\s+(?:requirements?|qualifications?|skills?)
        |you\s+(?:will|must|should)\s+have
        |we(?:'re|\s+are)?\s+looking\s+for
    ){_REQ_PAREN}\s*:?\s*$""",
    re.IGNORECASE | re.VERBOSE,
)

PREFERRED_HEADER_RE = re.compile(
    rf"""^(?:
        preferred(?:\s+(?:or\s+bonus|[/&]\s*nice[\s\-]?to[\s\-]?have))?(?:\s+{_REQ_TAIL})?
        |nice[\s\-]?to[\s\-]?have(?:\s+{_REQ_TAIL})?
        |good[\s\-]?to[\s\-]?have(?:\s+{_REQ_TAIL})?
        |bonus(?:\s+(?:points?|{_REQ_TAIL}))?
        |optional(?:\s+{_REQ_TAIL})?
        |desirable(?:\s+{_REQ_TAIL})?
        |additional(?:\s+(?:technical\s+)?(?:skills?|qualifications?|experience))?
        |plus(?:es)?(?:\s+{_REQ_TAIL})?
        |would\s+be\s+(?:a\s+)?(?:plus|bonus|advantage)
    ){_PREF_PAREN}\s*:?\s*$""",
    re.IGNORECASE | re.VERBOSE,
)

NEUTRAL_HEADER_RE = re.compile(
    r"""^(?:
        (?:key\s+|core\s+|primary\s+|job\s+)?responsibilit(?:y|ies)
        |(?:key\s+|daily\s+)?duties
        |what\s+you(?:'ll|\s+will)?\s+do
        |about(?:\s+(?:us|the\s+(?:company|team|role|position|job)))?
        |(?:company|role|position|job)\s+(?:overview|summary|description)
        |(?:our\s+)?(?:company|team|culture|mission)
        |benefits?(?:\s*(?:&|and|/)\s*perks?)?
        |perks?(?:\s*(?:&|and|/)\s*benefits?)?
        |compensation(?:\s*(?:&|and|/)\s*benefits?)?
        |(?:salary|pay)(?:\s*(?:&|and|/)\s*benefits?)?
        |what\s+we\s+offer
        |how\s+to\s+apply
        |equal\s+opportunity(?:\s+employer)?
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

_DECORATION_PREFIX_RE = re.compile(r"^(?:#{1,6}\s+|\d+[.)]\s+|[•\-\*]\s+)+")


def _clean_header_token(raw: str) -> str:
    """Strip markdown headings, list bullets, numbering, and emphasis markers."""
    text = raw.strip()
    while True:
        updated = _DECORATION_PREFIX_RE.sub("", text).strip()
        updated = updated.strip("*_`~-– ").strip()
        if updated == text:
            return updated
        text = updated


def _match_header_label(candidate: str) -> str | None:
    """Return 'required', 'preferred', 'other' (neutral), or None."""
    if not candidate or len(candidate) > 80:
        return None
    if PREFERRED_HEADER_RE.match(candidate):
        return "preferred"
    if REQUIRED_HEADER_RE.match(candidate):
        return "required"
    if NEUTRAL_HEADER_RE.match(candidate):
        return "other"
    return None


def _parse_header_line(line: str) -> tuple[str | None, str]:
    """
    Detect standalone or inline section headers.

    Returns ``(label, inline_content)`` when a header is recognized, or
    ``(None, line)`` for ordinary content lines.
    """
    stripped = line.strip()
    if not stripped:
        return None, line

    # 1. Check standalone header lines (with optional trailing colon)
    cleaned_whole = _clean_header_token(stripped.rstrip(":"))
    if len(stripped) <= 90:
        label = _match_header_label(cleaned_whole)
        if label is not None:
            return label, ""

    # 2. Check inline `Header: item1, item2` lines
    if ":" in stripped:
        prefix, rest = stripped.split(":", 1)
        cleaned_prefix = _clean_header_token(prefix)
        label = _match_header_label(cleaned_prefix)
        if label is not None:
            cleaned_rest = rest.lstrip("*_ \t").strip()
            return label, cleaned_rest

    return None, line


def _classify_segments(text: str) -> tuple[dict[str, str], bool]:
    """
    Split *text* into labelled segments: "required", "preferred", "other".

    Returns ``(segments_dict, has_explicit_required_section)``.
    """
    segments: dict[str, list[str]] = {
        "required": [],
        "preferred": [],
        "other": [],
    }
    current_label = "other"
    has_required_section = False

    for line in text.splitlines():
        label, inline_content = _parse_header_line(line)
        if label is not None:
            current_label = label
            if label == "required":
                has_required_section = True
            if inline_content:
                segments[current_label].append(inline_content)
            continue
        segments[current_label].append(line)

    return {lbl: "\n".join(lines) for lbl, lines in segments.items()}, has_required_section


# ---------------------------------------------------------------------------
# JobParser
# ---------------------------------------------------------------------------

class JobParser:
    """Heuristic-based job description parser."""

    @staticmethod
    def parse(text: str, title: str | None = None) -> JobParseResponse:
        segments, has_required_section = _classify_segments(text)

        # When an explicit Required section exists, keep neutral ("other")
        # sections isolated so company descriptions/responsibilities do not
        # inflate mandatory required_skills. Otherwise preserve fallback to
        # "other" for headerless job descriptions.
        required_text = segments["required"] if has_required_section else segments["other"]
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
    def _extract_job_title(text: str, explicit_title: str | None = None) -> str | None:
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
                cleaned_line = _clean_header_token(line.rstrip(":"))
                if _match_header_label(cleaned_line) is not None:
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
    def _extract_experience_years(text: str) -> int | None:
        """Return the highest year count mentioned (most demanding requirement)."""
        matches = EXPERIENCE_RE.findall(text)
        if not matches:
            return None
        # matches are tuples (lower, upper) where upper may be ''
        years = [int(m[0]) for m in matches if m[0].isdigit()]
        return max(years) if years else None

    @staticmethod
    def _extract_education_requirements(text: str) -> list[str]:
        """Extract degree/education requirement phrases without fabricating."""
        matches = EDUCATION_REQ_RE.findall(text)
        seen: set[str] = set()
        result: list[str] = []
        for match in matches:
            cleaned = re.sub(r"\s+", " ", match).strip(" .,:;")
            if cleaned and cleaned.lower() not in seen:
                seen.add(cleaned.lower())
                result.append(cleaned)
        return result

    @staticmethod
    def _extract_certifications(text: str) -> list[str]:
        return extract_certifications(text)

    @staticmethod
    def _extract_employment_type(text: str) -> str | None:
        m = EMPLOYMENT_TYPE_RE.search(text)
        if not m:
            return None
        raw = re.sub(r"\s+", " ", m.group(0)).strip().lower().replace(" ", "")
        return _EMPLOYMENT_CANONICAL.get(raw) or _EMPLOYMENT_CANONICAL.get(
            m.group(0).strip().lower()
        )

    @staticmethod
    def _extract_experience_level(text: str) -> str | None:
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
