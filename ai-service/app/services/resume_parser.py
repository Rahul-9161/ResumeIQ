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
        |INTERNSHIPS?(?:\s+EXPERIENCE)?
        |EDUCATION(?:AL\s+BACKGROUND)?
        |ACADEMIC(?:\s+BACKGROUND)?
        |QUALIFICATIONS?
        |(?:TECHNICAL|SOFT|KEY)\s+SKILLS?(?:\s+[&+]\s+TECHNOLOGIES?)?
        |SKILLS?(?:\s+[&+]\s+TECHNOLOGIES?)?
        |CORE\s+COMPETENC(?:Y|IES)
        |TECHNICAL\s+(?:PROFICIENCIES|COMPETENCIES)
        |EXPERTISE
        |PROJECT\s+EXPERIENCE
        |(?:PERSONAL|SIDE|ACADEMIC|KEY)?\s*PROJECTS?(?:\s+[&+]\s+ACHIEVEMENTS?)?
        |CERTIFICATIONS?
        |ACHIEVEMENTS?
        |ACCOMPLISHMENTS?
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

_HEADER_DECORATION_RE = re.compile(r"^(?:#{1,6}\s+|\d+[.)]\s+|[•\-\*]\s+)+")
_BULLET_PREFIX_RE = re.compile(
    r"^[ \t]*(?:\(cid:127\)|[\x7f\-\*\u2022\u25cf\u25cb\u25e6\u25aa\u25ab\u2023\u2219\u2043\uf0b7\uf0a7\uf0d8\uf076\uf0fc])[ \t]*"
)
_CONTINUATION_TAIL_RE = re.compile(
    r"(?:[,;\-(]|\b(?:and|or|with|for|to|of|in|on|using|via|by|the|a|an))\s*$",
    re.IGNORECASE,
)
_TRAILING_DATE_RANGE_RE = re.compile(
    r"(?:\s*[|,\-–—]\s*)?\(?\b(?:19|20)\d{2}\b(?:\s*[-–—]\s*(?:\b(?:19|20)\d{2}\b|Present|Current|Now|Expected))?\)?",
    re.IGNORECASE,
)
_INSTITUTION_HINT_RE = re.compile(
    r"\b(?:university|institute|college|school|academy|polytechnic|iit|nit|iiit|bits|mit)\b",
    re.IGNORECASE,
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

def _clean_section_header(line: str) -> str:
    """Strip markdown headings, list bullets, numbering, and emphasis markers."""
    text = line.strip()
    while True:
        updated = _HEADER_DECORATION_RE.sub("", text).strip()
        updated = updated.strip("*_`:~-– ").strip()
        if updated == text:
            return updated
        text = updated


def _split_into_sections(lines: list[str]) -> dict[str, list[str]]:
    """
    Walk *lines* and split into named sections using SECTION_HEADER_RE.

    Returns a dict mapping normalised section name → list of content lines.
    The key ``"_header"`` holds lines before the first detected section.
    """
    sections: dict[str, list[str]] = {"_header": []}
    current = "_header"
    for line in lines:
        stripped = line.strip()
        cleaned = _clean_section_header(stripped) if stripped else ""
        if cleaned and SECTION_HEADER_RE.match(cleaned):
            current = cleaned.upper().rstrip(":").strip()
            sections.setdefault(current, [])
        else:
            sections.setdefault(current, []).append(line)
    return sections


def _section_text(sections: dict[str, list[str]], *keys: str) -> str:
    """Return joined text for the first matching section key (case-insensitive)."""
    upper_map = {k.upper(): v for k, v in sections.items()}
    for key in keys:
        for candidate in [key.upper(), key.upper().rstrip(":").strip()]:
            if candidate in upper_map:
                return "\n".join(upper_map[candidate]).strip()
    return ""


def _section_lines(sections: dict[str, list[str]], *keys: str) -> list[str]:
    """Return lines from all matching section keys in requested order."""
    upper_map = {k.upper(): v for k, v in sections.items()}
    collected: list[str] = []
    seen_keys: set[str] = set()
    for key in keys:
        norm = key.upper().rstrip(":").strip()
        if norm in upper_map and norm not in seen_keys:
            seen_keys.add(norm)
            collected.extend(upper_map[norm])
    return collected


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
    def _extract_email(text: str) -> str | None:
        match = EMAIL_RE.search(text)
        return match.group(0) if match else None

    @staticmethod
    def _extract_phone(text: str) -> str | None:
        match = PHONE_RE.search(text)
        return match.group(0) if match else None

    # ------------------------------------------------------------------
    # Full name
    # Heuristic: scan the first 10 non-empty lines for a line that looks
    # like a person's name (title-cased, 2–5 words, no digits/URLs/email).
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_full_name(lines: list[str]) -> str | None:
        candidates = [line.strip() for line in lines if line.strip()][:10]
        for line in candidates:
            # Skip lines that contain email, URL or digits
            if EMAIL_RE.search(line) or URL_RE.search(line):
                continue
            if re.search(r"\d", line):
                continue
            # Skip section headers
            cleaned_header = _clean_section_header(line)
            if cleaned_header and SECTION_HEADER_RE.match(cleaned_header):
                continue
            if NAME_RE.match(line):
                return line.strip()
        return None

    # ------------------------------------------------------------------
    # Summary / Objective
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_summary(sections: dict[str, list[str]]) -> str | None:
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
    def _extract_experience(sections: dict[str, list[str]]) -> list[ExperienceEntry]:
        lines = _section_lines(
            sections,
            "EXPERIENCE",
            "WORK EXPERIENCE",
            "PROFESSIONAL EXPERIENCE",
            "EMPLOYMENT HISTORY",
            "EMPLOYMENT",
            "INTERNSHIPS",
            "INTERNSHIP",
            "INTERNSHIP EXPERIENCE",
        )
        if not lines:
            return []

        entries: list[ExperienceEntry] = []
        current_lines: list[str] = []

        def _flush(buf: list[str]) -> None:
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
    def _parse_experience_block(lines: list[str]) -> ExperienceEntry | None:
        """Extract a single experience entry from a block of lines."""
        if not lines:
            return None

        title: str | None = None
        company: str | None = None
        start_date: str | None = None
        end_date: str | None = None
        desc_lines: list[str] = []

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
    def _extract_education(sections: dict[str, list[str]]) -> list[EducationEntry]:
        lines = _section_lines(
            sections,
            "EDUCATION",
            "EDUCATIONAL BACKGROUND",
            "ACADEMIC BACKGROUND",
            "QUALIFICATIONS",
        )
        if not lines:
            return []

        entries: list[EducationEntry] = []
        current_lines: list[str] = []

        def _flush(buf: list[str]) -> None:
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
    def _strip_education_dates(text: str) -> str:
        """Remove date ranges and standalone years/separators from an education field."""
        cleaned = _TRAILING_DATE_RANGE_RE.sub("", text)
        return cleaned.strip(" |,–-;.")

    @staticmethod
    def _split_single_line_education(line: str) -> tuple[str | None, str | None]:
        """Extract (degree, institution) from single-line 'Degree | Institution | Year' variants."""
        # 1. Pipe-delimited parts (e.g., "B.Tech CS | ABC Institute | 2022-2026")
        if "|" in line:
            parts = [ResumeParser._strip_education_dates(p) for p in line.split("|")]
            parts = [p for p in parts if p]
            deg = next((p for p in parts if DEGREE_RE.search(p)), None)
            inst = next(
                (p for p in parts if p != deg and re.match(r"^[A-Z]", p)),
                None,
            )
            return deg, inst

        # 2. Dash-delimited or comma-delimited where an institution keyword appears
        dash_parts = [
            ResumeParser._strip_education_dates(p)
            for p in re.split(r"\s+[–\-—]\s+", line)
        ]
        dash_parts = [p for p in dash_parts if p]
        if len(dash_parts) >= 2:
            deg = next((p for p in dash_parts if DEGREE_RE.search(p)), None)
            inst = next(
                (
                    p
                    for p in dash_parts
                    if p != deg and _INSTITUTION_HINT_RE.search(p) and re.match(r"^[A-Z]", p)
                ),
                None,
            )
            if deg and inst:
                return deg, inst

        comma_parts = [ResumeParser._strip_education_dates(p) for p in line.split(",")]
        comma_parts = [p for p in comma_parts if p]
        if len(comma_parts) >= 2:
            inst_idx = next(
                (
                    i
                    for i, p in enumerate(comma_parts)
                    if not DEGREE_RE.search(p) and _INSTITUTION_HINT_RE.search(p)
                ),
                None,
            )
            if inst_idx is not None:
                deg_parts = [p for i, p in enumerate(comma_parts) if i != inst_idx]
                deg = ", ".join(deg_parts).strip(" ,") or None
                inst = comma_parts[inst_idx]
                if deg and DEGREE_RE.search(deg):
                    return deg, inst

        return None, None

    @staticmethod
    def _parse_education_block(lines: list[str]) -> EducationEntry | None:
        if not lines:
            return None

        degree: str | None = None
        institution: str | None = None
        year: str | None = None

        full_text = " ".join(line.strip() for line in lines if line.strip())

        # Year (prefer most recent 4-digit year in the block)
        years = YEAR_RE.findall(full_text)
        if years:
            year = max(years)

        for raw_line in lines:
            stripped = _BULLET_PREFIX_RE.sub("", raw_line.strip()).strip()
            if not stripped:
                continue

            if DEGREE_RE.search(stripped):
                single_deg, single_inst = ResumeParser._split_single_line_education(stripped)
                if single_deg:
                    if degree is None:
                        degree = single_deg
                    if institution is None and single_inst:
                        institution = single_inst
                    continue
                if degree is None:
                    cleaned_deg = ResumeParser._strip_education_dates(stripped)
                    degree = cleaned_deg or DEGREE_RE.search(stripped).group(0)
                continue

            if YEAR_RE.fullmatch(stripped):
                continue

            cleaned_inst = ResumeParser._strip_education_dates(stripped)
            if (
                institution is None
                and cleaned_inst
                and re.match(r"^[A-Z]", cleaned_inst)
                and not re.match(r"^(?:GPA|CGPA|Percentage|Grade)\b", cleaned_inst, re.IGNORECASE)
            ):
                institution = cleaned_inst

        if not (degree or institution):
            return None

        return EducationEntry(degree=degree, institution=institution, year=year)

    # ------------------------------------------------------------------
    # Projects
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_projects(sections: dict[str, list[str]]) -> list[ProjectEntry]:
        lines = _section_lines(
            sections,
            "PROJECTS",
            "PROJECT",
            "PROJECT EXPERIENCE",
            "PERSONAL PROJECTS",
            "SIDE PROJECTS",
            "ACADEMIC PROJECTS",
            "ACADEMIC PROJECT",
            "KEY PROJECTS",
            "KEY PROJECT",
            "PROJECTS & ACHIEVEMENTS",
        )
        if not lines:
            return []

        entries: list[ProjectEntry] = []
        current_lines: list[str] = []

        def _flush(buf: list[str]) -> None:
            entry = ResumeParser._parse_project_block(buf)
            if entry:
                entries.append(entry)

        def _next_non_empty(start_idx: int) -> str:
            for j in range(start_idx + 1, len(lines)):
                cand = lines[j].strip()
                if cand:
                    return cand
            return ""

        for idx, line in enumerate(lines):
            stripped = line.strip()
            if not stripped:
                if current_lines:
                    _flush(current_lines)
                    current_lines = []
                continue

            is_bullet = bool(_BULLET_PREFIX_RE.match(stripped))
            is_url = bool(PROJECT_URL_RE.match(stripped))

            if current_lines and not is_bullet and not is_url:
                prev_non_empty = next(
                    (ln.strip() for ln in reversed(current_lines) if ln.strip()),
                    "",
                )
                prev_unfinished = bool(_CONTINUATION_TAIL_RE.search(prev_non_empty))
                next_line = _next_non_empty(idx)
                followed_by_bullet_or_url = bool(
                    next_line
                    and (_BULLET_PREFIX_RE.match(next_line) or PROJECT_URL_RE.match(next_line))
                )
                looks_like_title = (
                    len(stripped) <= 60
                    and re.match(r"^[A-Z]", stripped) is not None
                    and not stripped.endswith((".", ";"))
                    and not re.match(r"^Technologies\s*:", stripped, re.IGNORECASE)
                    and not prev_unfinished
                    and (
                        followed_by_bullet_or_url
                        or prev_non_empty.endswith((".", "!", "?"))
                    )
                )
                if looks_like_title:
                    _flush(current_lines)
                    current_lines = [line]
                    continue

            current_lines.append(line)

        if current_lines:
            _flush(current_lines)

        return entries

    @staticmethod
    def _parse_project_block(lines: list[str]) -> ProjectEntry | None:
        if not lines:
            return None

        name: str | None = None
        url: str | None = None
        desc_lines: list[str] = []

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
        sections: dict[str, list[str]], raw_text: str
    ) -> list[str]:
        """
        Extract certifications from a dedicated Certifications section first,
        then augment with known certification patterns across non-soft-skill sections.
        """
        certs: list[str] = []
        seen: set[str] = set()

        section_lines = _section_lines(sections, "CERTIFICATIONS", "CERTIFICATION")
        for line in section_lines:
            cleaned = line.strip().lstrip("-•* ").strip()
            if cleaned and cleaned.lower() not in seen:
                seen.add(cleaned.lower())
                certs.append(cleaned)

        # Scan line-by-line across parsed sections (excluding SOFT SKILLS /
        # header blobs) so regex whitespace never bridges across section breaks.
        scan_lines: list[str] = []
        for sec_name, sec_lines in sections.items():
            if sec_name.upper() in {"SOFT SKILLS", "CORE COMPETENCIES"}:
                continue
            scan_lines.extend(sec_lines)
        if not scan_lines and raw_text:
            scan_lines = raw_text.splitlines()

        for line in scan_lines:
            for cert in extract_certifications(line):
                cert_low = cert.lower()
                if cert_low not in seen and not any(
                    cert_low in existing.lower() or existing.lower() in cert_low
                    for existing in certs
                ):
                    seen.add(cert_low)
                    certs.append(cert)

        return certs
