"""
Resume section detection and structured data extraction.

Design principles
-----------------
- NEVER fabricate information.  Any field that cannot be reliably extracted
  is returned as None or an empty list — never guessed.
- Section detection is regex-driven on a line-by-line basis so it is
  resilient to varying whitespace and capitalisation.
- Skill extraction is delegated to app.constants.extract_skills so that
  casing rules (C, C++, .NET …) are applied consistently project-wide.
"""

import logging
import re
from typing import List, Optional

from app.constants import extract_certifications, extract_skills
from app.schemas.parse import (
    EducationEntry,
    ExperienceEntry,
    ProjectEntry,
    ResumeParseResponse,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Contact patterns
# ---------------------------------------------------------------------------
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[a-zA-Z]{2,}")
PHONE_RE = re.compile(r"[\+]?[\d][\d\s\-\(\)]{7,15}[\d]")
URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)

# ---------------------------------------------------------------------------
# Full-name heuristic: title-cased words, 2–5 tokens, no digits/symbols.
# Applied only to the first few non-empty lines of the resume.
# ---------------------------------------------------------------------------
NAME_RE = re.compile(
    r"^[A-Z][a-zA-Z'\-]+(?:\s+[A-Z][a-zA-Z'\-]+){1,4}$"
)

# ---------------------------------------------------------------------------
# Section header detection
# ---------------------------------------------------------------------------
SECTION_HEADER_RE = re.compile(
    r"""^(?:
        (?:PROFESSIONAL\s+)?SUMMARY
        |OBJECTIVE
        |PROFILE
        |ABOUT(?:\s+ME)?
        |(?:WORK\s+)?EXPERIENCE
        |PROFESSIONAL\s+EXPERIENCE
        |EMPLOYMENT(?:\s+HISTORY)?
        |EDUCATION(?:AL\s+BACKGROUND)?
        |ACADEMIC(?:\s+BACKGROUND)?
        |QUALIFICATIONS?
        |(?:TECHNICAL\s+)?SKILLS?(?:\s+[&+]\s+TECHNOLOGIES?)?
        |EXPERTISE
        |PROJECTS?(?:\s+[&+]\s+ACHIEVEMENTS?)?
        |PERSONAL\s+PROJECTS?
        |SIDE\s+PROJECTS?
        |CERTIFICATIONS?
        |AWARDS?
        |HONOURS?
        |PUBLICATIONS?
        |LANGUAGES?
        |INTERESTS?
        |REFERENCES?
        |VOLUNTEER(?:ING)?
    )\s*:?\s*$""",
    re.IGNORECASE | re.VERBOSE,
)

# ---------------------------------------------------------------------------
# Experience date patterns
# ---------------------------------------------------------------------------
_MONTHS = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?"
    r"|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
)
DATE_RANGE_RE = re.compile(
    rf"({_MONTHS}\.?\s*\d{{4}}|\d{{4}})\s*[-–—]\s*"
    rf"({_MONTHS}\.?\s*\d{{4}}|\d{{4}}|Present|Current|Now)",
    re.IGNORECASE,
)
YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")

# ---------------------------------------------------------------------------
# Education keywords
# ---------------------------------------------------------------------------
DEGREE_RE = re.compile(
    r"\b(B\.?S\.?|M\.?S\.?|Ph\.?D\.?|B\.?A\.?|M\.?A\.?|MBA|B\.?Tech|M\.?Tech"
    r"|Bachelor(?:'?s)?|Master(?:'?s)?|Associate(?:'?s)?|Doctorate"
    r"|B\.?E\.?|M\.?E\.?|B\.?Sc\.?|M\.?Sc\.?|B\.?Com\.?|M\.?Com\.?)\b",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Project URL pattern
# ---------------------------------------------------------------------------
PROJECT_URL_RE = re.compile(r"https?://\S+|github\.com/\S+", re.IGNORECASE)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _split_into_sections(lines: List[str]) -> dict[str, List[str]]:
    """
    Walk *lines* and split into named sections using SECTION_HEADER_RE.

    Returns a dict mapping normalised section name → list of content lines.
    The key ``"_header"`` holds lines before the first detected section.
    """
    sections: dict[str, List[str]] = {"_header": []}
    current = "_header"
    for line in lines:
        stripped = line.strip()
        if SECTION_HEADER_RE.match(stripped):
            current = stripped.upper().rstrip(":").strip()
            sections.setdefault(current, [])
        else:
            sections.setdefault(current, []).append(line)
    return sections


def _section_text(sections: dict[str, List[str]], *keys: str) -> str:
    """Return joined text for the first matching section key (case-insensitive)."""
    upper_map = {k.upper(): v for k, v in sections.items()}
    for key in keys:
        for candidate in [key.upper(), key.upper().rstrip(":").strip()]:
            if candidate in upper_map:
                return "\n".join(upper_map[candidate]).strip()
    return ""


def _section_lines(sections: dict[str, List[str]], *keys: str) -> List[str]:
    upper_map = {k.upper(): v for k, v in sections.items()}
    for key in keys:
        if key.upper() in upper_map:
            return upper_map[key.upper()]
    return []


# ---------------------------------------------------------------------------
# ResumeParser
# ---------------------------------------------------------------------------

class ResumeParser:
    """Heuristic-based resume parser.

    Every extraction method returns None or [] when data is absent or
    ambiguous — it never constructs plausible-sounding but fake data.
    """

    @staticmethod
    def parse(raw_text: str) -> ResumeParseResponse:
        if not raw_text or not raw_text.strip():
            return ResumeParseResponse(raw_text=raw_text or "")

        lines = raw_text.splitlines()
        sections = _split_into_sections(lines)

        return ResumeParseResponse(
            full_name=ResumeParser._extract_full_name(lines),
            email=ResumeParser._extract_email(raw_text),
            phone=ResumeParser._extract_phone(raw_text),
            summary=ResumeParser._extract_summary(sections),
            skills=extract_skills(raw_text),
            experience=ResumeParser._extract_experience(sections),
            education=ResumeParser._extract_education(sections),
            projects=ResumeParser._extract_projects(sections),
            certifications=ResumeParser._extract_certifications(sections, raw_text),
            raw_text=raw_text,
        )

    # ------------------------------------------------------------------
    # Contact info
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_email(text: str) -> Optional[str]:
        match = EMAIL_RE.search(text)
        return match.group(0) if match else None

    @staticmethod
    def _extract_phone(text: str) -> Optional[str]:
        match = PHONE_RE.search(text)
        return match.group(0) if match else None

    # ------------------------------------------------------------------
    # Full name
    # Heuristic: scan the first 10 non-empty lines for a line that looks
    # like a person's name (title-cased, 2–5 words, no digits/URLs/email).
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_full_name(lines: List[str]) -> Optional[str]:
        candidates = [line.strip() for line in lines if line.strip()][:10]
        for line in candidates:
            # Skip lines that contain email, URL or digits
            if EMAIL_RE.search(line) or URL_RE.search(line):
                continue
            if re.search(r"\d", line):
                continue
            # Skip section headers
            if SECTION_HEADER_RE.match(line):
                continue
            if NAME_RE.match(line):
                return line.strip()
        return None

    # ------------------------------------------------------------------
    # Summary / Objective
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_summary(sections: dict[str, List[str]]) -> Optional[str]:
        text = _section_text(
            sections,
            "SUMMARY",
            "PROFESSIONAL SUMMARY",
            "OBJECTIVE",
            "PROFILE",
            "ABOUT ME",
            "ABOUT",
        )
        if not text:
            return None
        # Trim to reasonable length (first 800 chars) to avoid returning
        # the entire document if section detection misfired.
        text = text[:800].strip()
        return text if text else None

    # ------------------------------------------------------------------
    # Experience
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_experience(sections: dict[str, List[str]]) -> List[ExperienceEntry]:
        lines = _section_lines(
            sections,
            "EXPERIENCE",
            "WORK EXPERIENCE",
            "PROFESSIONAL EXPERIENCE",
            "EMPLOYMENT HISTORY",
            "EMPLOYMENT",
        )
        if not lines:
            return []

        entries: List[ExperienceEntry] = []
        current_lines: List[str] = []

        def _flush(buf: List[str]) -> None:
            entry = ResumeParser._parse_experience_block(buf)
            if entry:
                entries.append(entry)

        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue
            # A new entry starts when we see a date range on the line
            if DATE_RANGE_RE.search(stripped) and current_lines:
                _flush(current_lines)
                current_lines = [line]
            else:
                current_lines.append(line)

        if current_lines:
            _flush(current_lines)

        return entries

    @staticmethod
    def _parse_experience_block(lines: List[str]) -> Optional[ExperienceEntry]:
        """Extract a single experience entry from a block of lines."""
        if not lines:
            return None

        title: Optional[str] = None
        company: Optional[str] = None
        start_date: Optional[str] = None
        end_date: Optional[str] = None
        desc_lines: List[str] = []

        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue
            m = DATE_RANGE_RE.search(stripped)
            if m:
                start_date = m.group(1).strip()
                end_date = m.group(2).strip()
                # Title / company are often on the same line, before the date
                before = stripped[: m.start()].strip(" |,@–-")
                if before:
                    parts = re.split(r"\s*[|,@–\-]\s*", before, maxsplit=1)
                    title = parts[0].strip() or None
                    raw_company = parts[1].strip(" |,@–-") if len(parts) > 1 else ""
                    company = raw_company or None
            elif title is None and stripped:
                # First non-date line is assumed to be title/company
                parts = re.split(r"\s*[|,@–\-]\s*", stripped, maxsplit=1)
                title = parts[0].strip() or None
                raw_company = parts[1].strip(" |,@–-") if len(parts) > 1 else ""
                company = raw_company or None
            else:
                desc_lines.append(stripped)

        if not (title or start_date):
            return None

        return ExperienceEntry(
            title=title,
            company=company,
            start_date=start_date,
            end_date=end_date,
            description="\n".join(desc_lines) if desc_lines else None,
        )

    # ------------------------------------------------------------------
    # Education
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_education(sections: dict[str, List[str]]) -> List[EducationEntry]:
        lines = _section_lines(
            sections,
            "EDUCATION",
            "EDUCATIONAL BACKGROUND",
            "ACADEMIC BACKGROUND",
            "QUALIFICATIONS",
        )
        if not lines:
            return []

        entries: List[EducationEntry] = []
        current_lines: List[str] = []

        def _flush(buf: List[str]) -> None:
            entry = ResumeParser._parse_education_block(buf)
            if entry:
                entries.append(entry)

        for line in lines:
            stripped = line.strip()
            if not stripped:
                if current_lines:
                    _flush(current_lines)
                    current_lines = []
            else:
                # Start a new block when we see a degree keyword
                if DEGREE_RE.search(stripped) and current_lines:
                    _flush(current_lines)
                    current_lines = [line]
                else:
                    current_lines.append(line)

        if current_lines:
            _flush(current_lines)

        return entries

    @staticmethod
    def _parse_education_block(lines: List[str]) -> Optional[EducationEntry]:
        if not lines:
            return None

        degree: Optional[str] = None
        institution: Optional[str] = None
        year: Optional[str] = None

        full_text = " ".join(line.strip() for line in lines if line.strip())

        # Degree
        dm = DEGREE_RE.search(full_text)
        if dm:
            degree = dm.group(0)

        # Year
        years = YEAR_RE.findall(full_text)
        if years:
            # Prefer the most recent year
            year = max(years)

        # Institution: heuristic — look for capitalised words not in the
        # degree token or year.  Accept the first line that is not purely
        # degree/year as the institution name.
        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue
            if DEGREE_RE.search(stripped) or YEAR_RE.fullmatch(stripped):
                continue
            if re.match(r"^[A-Z]", stripped):
                institution = stripped.strip(".,;")
                break

        if not (degree or institution):
            return None

        return EducationEntry(degree=degree, institution=institution, year=year)

    # ------------------------------------------------------------------
    # Projects
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_projects(sections: dict[str, List[str]]) -> List[ProjectEntry]:
        lines = _section_lines(
            sections,
            "PROJECTS",
            "PROJECT",
            "PERSONAL PROJECTS",
            "SIDE PROJECTS",
            "PROJECTS & ACHIEVEMENTS",
        )
        if not lines:
            return []

        entries: List[ProjectEntry] = []
        current_lines: List[str] = []

        def _flush(buf: List[str]) -> None:
            entry = ResumeParser._parse_project_block(buf)
            if entry:
                entries.append(entry)

        for line in lines:
            stripped = line.strip()
            if not stripped:
                if current_lines:
                    _flush(current_lines)
                    current_lines = []
                continue
            # Heuristic: a new project begins at a bold-like short line
            # (≤ 60 chars, no bullet, starts with capital).
            is_title_line = (
                len(stripped) <= 60
                and not stripped.startswith(("-", "•", "*"))
                and re.match(r"^[A-Z]", stripped)
            )
            if is_title_line and current_lines:
                _flush(current_lines)
                current_lines = [line]
            else:
                current_lines.append(line)

        if current_lines:
            _flush(current_lines)

        return entries

    @staticmethod
    def _parse_project_block(lines: List[str]) -> Optional[ProjectEntry]:
        if not lines:
            return None

        name: Optional[str] = None
        url: Optional[str] = None
        desc_lines: List[str] = []

        for i, line in enumerate(lines):
            stripped = line.strip()
            if not stripped:
                continue
            u = PROJECT_URL_RE.search(stripped)
            if u:
                url = u.group(0)
            if i == 0 and len(stripped) <= 80:
                name = stripped.rstrip(":-–")
            else:
                desc_lines.append(stripped)

        if not name and not desc_lines:
            return None

        # Extract technologies mentioned in the block
        block_text = "\n".join(line.strip() for line in lines)
        techs = extract_skills(block_text)

        return ProjectEntry(
            name=name,
            description="\n".join(desc_lines) if desc_lines else None,
            technologies=techs,
            url=url,
        )

    # ------------------------------------------------------------------
    # Certifications
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_certifications(
        sections: dict[str, List[str]], raw_text: str
    ) -> List[str]:
        """
        Extract certifications from a dedicated Certifications section first,
        then augment with known certification patterns across the resume text.
        """
        certs: List[str] = []
        seen: set[str] = set()

        section_lines = _section_lines(sections, "CERTIFICATIONS", "CERTIFICATION")
        for line in section_lines:
            cleaned = line.strip().lstrip("-•* ").strip()
            if cleaned and cleaned.lower() not in seen:
                seen.add(cleaned.lower())
                certs.append(cleaned)

        for cert in extract_certifications(raw_text):
            if cert.lower() not in seen and not any(
                cert.lower() in existing.lower() for existing in certs
            ):
                seen.add(cert.lower())
                certs.append(cert)

        return certs
