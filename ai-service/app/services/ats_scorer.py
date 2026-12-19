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

Keyword match — stopword and technical-token handling
--------------------------------------------------
Common English words (articles, prepositions, generic verbs) are removed
before computing overlap so that "the", "and", "work", etc. do not inflate
the score.  STOPWORDS deliberately excludes technical terms (sql, api, aws,
git, docker …) so those are still counted.

Compound phrases (Spring Boot, Machine Learning, GitHub Actions, REST API),
dotted/punctuated tokens (CI/CD, C++, C#, .NET, Node.js, scikit-learn),
canonical aliases (Vue/Vue.js, Express/Express.js, Postgres/PostgreSQL,
K8s/Kubernetes, NLP/Natural Language Processing), 2-character acronyms
(AI, ML, UI, UX, QA, DB, OS, S3), context-guarded 1-character languages
(Go, R, C), and safe singular/plural variations are normalized before set
comparison.

Normalisation guarantee
-----------------------
Every sub-score is capped at 100 before the weighted sum.  The weighted sum
itself is additionally capped at 100, so the total score is always in [0, 100].
"""

import logging
import re

from app.constants import STOPWORDS, extract_skills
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
_STANDARD_EXPERIENCED_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Experience", ("experience",)),
    ("Education", ("education",)),
    ("Skills", ("skills",)),
    ("Summary/Objective", ("summary", "objective")),
    ("Projects", ("projects",)),
)
_STANDARD_FRESHER_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Education", ("education",)),
    ("Skills", ("skills",)),
    ("Summary/Objective", ("summary", "objective")),
    ("Projects", ("projects",)),
)
_SECTION_HEADING_PATTERNS: dict[str, re.Pattern[str]] = {
    "experience": re.compile(
        r"^(?:"
        r"(?:(?:work|professional|relevant|industry|internship|work\s*&\s*internship)\s+)?(?:experience|employment(?:\s+history)?|internships?|training|industrial\s+training)"
        r"|(?:work|career)\s+history"
        r"|professional\s+background"
        r")$",
        re.IGNORECASE,
    ),
    "education": re.compile(
        r"^(?:education(?:al)?(?:\s+background)?|academic\s+background|qualifications?)$",
        re.IGNORECASE,
    ),
    "skills": re.compile(
        r"^(?:(?:technical|key|core)\s+skills?|skills?(?:\s+[&+]\s+technologies?)?|core\s+competenc(?:y|ies)|technical\s+(?:proficiencies|competencies)|tools\s+[&+]\s+technologies|tech\s+stack|expertise)$",
        re.IGNORECASE,
    ),
    "summary": re.compile(
        r"^(?:(?:(?:professional|executive|career)\s+)?summary|profile|about(?:\s+me)?)$",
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
    r"^[ \t]*(?:\(cid:127\)|[\x7f\u2022\u25cf\u25cb\u25e6\u25aa\u25ab\u2023\u2219\u2043\uf0b7\uf0a7\uf0d8\uf076\uf0fc]|[-*](?![-*])|\d{1,2}[.)](?=[ \t]+\S))(?=\s*\S)",
    re.MULTILINE,
)
_NUMBERED_BULLET_LINE_RE = re.compile(r"^[ \t]*\d{1,2}[.)][ \t]+(.+)$")
_NON_STANDARD_NUMBERED_HEADINGS: frozenset[str] = frozenset(
    {
        "soft skills", "certifications", "certification", "achievements",
        "accomplishments", "awards", "honours", "publications", "languages",
        "interests", "references", "volunteering",
    }
)
_LENGTH_WORD_RE = re.compile(r"[^\W_]+(?:[+#]{1,2}|(?:[.\-/–'’][^\W_]+)*)")

_NON_PLURAL_TOKENS: frozenset[str] = frozenset(
    {
        "aws", "devops", "kubernetes", "postgres", "redis", "pandas", "keras",
        "jenkins", "travis", "cypress", "nexus", "prometheus", "centos",
        "https", "oops", "cors", "bias", "saas", "paas", "iaas", "blas",
        "nestjs", "linux", "series", "species", "chassis", "analysis",
        "basis", "crisis", "synopsis", "diagnosis", "hypothesis", "thesis",
        "axis", "oasis", "ellipsis",
    }
)
_IRREGULAR_SINGULAR_MAP: dict[str, str] = {
    "caches": "cache",
}

_SPECIAL_KEYWORD_PATTERNS: list[tuple[re.Pattern[str], str, str]] = [
    (re.compile(r"\bc\+\+(?:\d{2})?(?!\w)", re.IGNORECASE), "c++", "C++"),
    (re.compile(r"\bc#(?!\w)", re.IGNORECASE), "c#", "C#"),
    (re.compile(r"\basp\.net\b", re.IGNORECASE), "asp.net", "ASP.NET"),
    (re.compile(r"(?<![A-Za-z0-9\-/])\.NET\b"), ".net", ".NET"),
    (re.compile(r"\b(?:ci\s*/\s*cd|cicd)\b", re.IGNORECASE), "ci/cd", "CI/CD"),
    # Meaningful multi-word compounds & canonical tech aliases preserved intact
    (re.compile(r"\bnatural\s+language\s+processing\b", re.IGNORECASE), "nlp", "NLP"),
    (re.compile(r"\b(?:postgresql|postgres)\b", re.IGNORECASE), "postgresql", "PostgreSQL"),
    (re.compile(r"\b(?:kubernetes|k8s)\b", re.IGNORECASE), "kubernetes", "Kubernetes"),
    (re.compile(r"\bmachine\s+learning\b", re.IGNORECASE), "machine learning", "Machine Learning"),
    (re.compile(r"\bdeep\s+learning\b", re.IGNORECASE), "deep learning", "Deep Learning"),
    (re.compile(r"\bcomputer\s+vision\b", re.IGNORECASE), "computer vision", "Computer Vision"),
    (re.compile(r"\bspring\s+security\b", re.IGNORECASE), "spring security", "Spring Security"),
    (re.compile(r"\bspring\s+boot\b", re.IGNORECASE), "spring boot", "Spring Boot"),
    (re.compile(r"\bgithub\s+actions\b", re.IGNORECASE), "github actions", "GitHub Actions"),
    (re.compile(r"\bgitlab\s+ci\b", re.IGNORECASE), "gitlab ci", "GitLab CI"),
    (re.compile(r"\btravis\s+ci\b", re.IGNORECASE), "travis ci", "Travis CI"),
    (re.compile(r"\btailwind\s+css\b", re.IGNORECASE), "tailwind css", "Tailwind CSS"),
    (re.compile(r"\bredis\s+streams\b", re.IGNORECASE), "redis streams", "Redis Streams"),
    (re.compile(r"\bhugging\s+face\b", re.IGNORECASE), "hugging face", "Hugging Face"),
    (re.compile(r"\bdesign\s+patterns?\b", re.IGNORECASE), "design pattern", "Design Patterns"),
    (re.compile(r"\brest(?:ful)?\s+apis?\b", re.IGNORECASE), "rest api", "REST API"),
    # Dotted / JS / ML canonical forms
    (re.compile(r"\b(?:node\.js|nodejs|node\s+js)\b", re.IGNORECASE), "node.js", "Node.js"),
    (re.compile(r"\b(?:next\.js|nextjs|next\s+js)\b", re.IGNORECASE), "next.js", "Next.js"),
    (re.compile(r"\b(?:react\.js|reactjs)\b", re.IGNORECASE), "react", "React"),
    (re.compile(r"\b(?:vue\.js|vuejs)\b", re.IGNORECASE), "vue", "Vue"),
    (re.compile(r"\b(?:express\.js|expressjs)\b", re.IGNORECASE), "express", "Express"),
    (re.compile(r"\b(?:scikit-learn|scikit\s+learn|sklearn)\b", re.IGNORECASE), "scikit-learn", "scikit-learn"),
    # Unambiguous uppercase 2-char technical acronyms & AWS S3
    (re.compile(r"(?i:\bAWS\s+(S3)\b)"), "s3", "S3"),
    (re.compile(r"\b(AI|ML|UI|UX|QA|DB|OS|S3)\b"), "__acronym__", "__acronym__"),
]

_TECH_SHORT_ACRONYM_KEYS: frozenset[str] = frozenset(
    {"ai", "ml", "ui", "ux", "qa", "db", "os", "s3"}
)
_PRESERVED_COMPOUND_AND_SPECIAL_KEYS: frozenset[str] = frozenset(
    {k for _, k, _ in _SPECIAL_KEYWORD_PATTERNS if k != "__acronym__"}
    | _TECH_SHORT_ACRONYM_KEYS
    | {"go", "r", "c"}
)

_GENERIC_PROSE_RECOMMENDATION_WORDS: frozenset[str] = frozenset(
    {
        "enthusiastic", "passionate", "dynamic", "proactive", "dedicated",
        "self", "starter", "driven", "detail", "oriented", "creative",
        "innovative", "clean", "reliable", "solid", "robust", "effective",
        "efficient", "modern", "growing", "paced", "various", "complex",
        "develop", "developing", "developed", "maintain", "maintaining",
        "maintained", "integrate", "integrating", "integrated", "collaborate",
        "collaborating", "participate", "participating", "assist", "assisting",
        "contribute", "contributing", "implement", "implementing", "implemented",
        "design", "designing", "designed", "deliver", "delivering", "delivered",
        "create", "creating", "created", "support", "supporting", "supported",
        "manage", "managing", "managed", "write", "writing", "written",
        "optimize", "optimizing", "optimized", "utilize", "utilizing",
        "leverage", "leveraging", "troubleshoot", "troubleshooting", "debug",
        "debugging", "responsible", "ability", "preferred", "required",
        "service", "services", "system", "systems", "solution", "solutions",
        "application", "applications", "project", "projects", "product",
        "products", "software", "platform", "platforms", "technology",
        "technologies", "tool", "tools", "code", "coding", "practice",
        "practices", "standard", "standards", "process", "processes",
        "feature", "features", "task", "tasks", "issue", "issues",
        "developer", "developers", "engineer", "engineers", "stack",
        "environment", "environments", "scalability", "scalable",
    }
)

_JD_EXPERIENCE_YEARS_RE = re.compile(
    r"(?:"
    r"\b(\d{1,2})\+?(?:\s*[-–]\s*(\d{1,2}))?\s*years?\s+(?:of\s+)?(?:[\w,\-/ ]{0,30}\s)?experience\b"
    r"|\bexperience\s*(?:required)?\s*[:\-–]\s*(?:minimum\s+|min\.?\s+|at\s+least\s+)?(\d{1,2})\+?(?:\s*[-–]\s*(\d{1,2}))?\s*years?\b"
    r"|\b(\d{1,2})\+?(?:\s*[-–]\s*(\d{1,2}))?\s*years?\s+(?:in|with)\s+(?:[\w,\-/ ]{0,25}\s)?(?:engineering|development|software|backend|frontend|full[\s\-]?stack|architecture|python|java|cloud|devops|industry|production|building|developing)\b"
    r")",
    re.IGNORECASE,
)
_JD_SENIORITY_EXPERIENCE_RE = re.compile(
    r"\b(?:senior|sr\.?|lead|principal|staff|architect|manager|mid[\s\-]?level|"
    r"mid[\s\-]?senior|proven\s+work\s+experience|prior\s+industry\s+experience)\b",
    re.IGNORECASE,
)
_JD_FRESHER_RE = re.compile(
    r"\b(?:fresher|freshers|entry[\s\-]?level|new\s+grad(?:uate)?s?|"
    r"campus\s+hire|trainee|intern(?:ship)?|0\s*[-–]\s*[12]\s*years?)\b",
    re.IGNORECASE,
)
_RECENT_GRAD_YEAR_MIN = 2024
_RESUME_YEAR_RE = re.compile(r"\b(?:19\d{2}|20\d{2})\b")
_EXPLICIT_FRESHER_SIGNAL_RE = re.compile(
    r"\b(?:fresher|freshers|undergraduate|student|pursuing|final[\s\-]?year|"
    r"campus\s+hire|semester|coursework|cgpa|sgpa|academic\s+projects?)\b",
    re.IGNORECASE,
)
_GRAD_DEGREE_EVIDENCE_RE = re.compile(
    r"\b(?:graduate|graduates|bachelor|bachelors|master|masters|b\.?tech|m\.?tech|"
    r"b\.?e\.?|m\.?e\.?|b\.?sc|m\.?sc|bca|mca|diploma)\b",
    re.IGNORECASE,
)

# Inline `Header: value` headings allow explicit top-level section patterns
# except descriptive labels (`Tech Stack:`, `Tools & Technologies:`, `Profile:`, `About:`,
# `Expertise:`) that often appear inline inside project bullets or bios.
_INLINE_SECTION_DISALLOWED: frozenset[str] = frozenset(
    {
        "tech stack",
        "tools & technologies",
        "tools + technologies",
        "profile",
        "about",
        "about me",
        "expertise",
    }
)
_BULLETED_LINE_RE = re.compile(
    r"^[ \t]*(?:\(cid:127\)|[\x7f\u2022\u25cf\u25cb\u25e6\u25aa\u25ab\u2023\u2219\u2043\uf0b7\uf0a7\uf0d8\uf076\uf0fc]|[-*](?![-*])|\d{1,2}[.)](?=[ \t]+\S))"
)

# Additional technical tool display casing for Priority 2 keyword recommendations
# without altering extract_skills() or global STOPWORDS.
_EXTRA_TECHNICAL_TOOLS: dict[str, str] = {
    "grafana": "Grafana",
    "prometheus": "Prometheus",
    "airflow": "Airflow",
    "datadog": "Datadog",
    "splunk": "Splunk",
    "sentry": "Sentry",
    "snowflake": "Snowflake",
    "bigquery": "BigQuery",
    "redshift": "Redshift",
    "clickhouse": "ClickHouse",
    "spark": "Spark",
    "flink": "Flink",
    "dbt": "dbt",
    "istio": "Istio",
    "envoy": "Envoy",
    "argocd": "ArgoCD",
    "vault": "Vault",
    "flyway": "Flyway",
    "liquibase": "Liquibase",
    "junit": "JUnit",
    "mockito": "Mockito",
    "uvicorn": "Uvicorn",
    "gunicorn": "Gunicorn",
    "locust": "Locust",
    "kibana": "Kibana",
    "logstash": "Logstash",
    "sonarqube": "SonarQube",
    "trivy": "Trivy",
    "keycloak": "Keycloak",
    "vercel": "Vercel",
    "grpc": "gRPC",
    "oauth2": "OAuth2",
}
_CAMEL_CASE_TECH_RE = re.compile(r"\b[a-z]+[A-Z][A-Za-z0-9]*\b")
_UPPER_TECH_CODE_RE = re.compile(r"^[A-Z]{2,5}\d?$")
_NON_TECH_ALL_CAPS: frozenset[str] = frozenset(
    {
        # Countries / currencies / cities / regions / timezones
        "USA", "INR", "USD", "EUR", "GBP", "CAD", "AUD", "UK", "US", "EU", "UAE",
        "BLR", "NCR", "NYC", "SFO", "DEL", "BOM", "HYD", "PNQ", "MAA", "CCU",
        "APAC", "EMEA", "LATAM", "NAMER", "IST", "EST", "PST", "CST", "MST", "UTC", "GMT",
        # Business / HR / roles / employment / compensation acronyms
        "CEO", "CTO", "CFO", "COO", "CMO", "CPO", "VP", "SVP", "EVP",
        "HR", "EEO", "DEI", "PDF", "FAQ", "WFH", "WFO", "WFA",
        "CTC", "LPA", "PTO", "ESOP", "SDE", "SWE", "FDE", "PM", "TPM", "EM", "AM",
        "KPI", "OKR", "SLA", "NDA", "BGV", "ROI", "JD", "CV", "TBD", "TBA", "ASAP", "FYI",
        "B2B", "B2C", "D2C", "SMB",
    }
)
_EDUCATIONAL_QUALIFICATION_TERMS: frozenset[str] = frozenset(
    {
        # Degree & academic qualification abbreviations
        "bca", "mca", "bba", "mba", "btech", "mtech", "bsc", "msc", "bcom", "mcom",
        "phd", "dphil", "llb", "llm", "mbbs", "bds", "bpharm", "mpharm",
        "pgdm", "pgdca", "diploma", "bachelor", "bachelors", "master", "masters",
        "doctorate", "degree", "degrees", "graduate", "graduates", "undergraduate",
        "postgraduate", "academic", "academics", "admission", "admissions",
        "alumni", "curriculum", "coursework", "percentage", "marks", "grade",
        "grades", "division", "honors", "honours", "aggregate",
        # Academic metrics, boards, exams & branch codes
        "cgpa", "sgpa", "gpa", "ssc", "hsc", "cbse", "icse", "isc",
        "iit", "nit", "iiit", "bits", "gate", "gre", "gmat", "toefl", "ielts",
        "cse", "ece", "eee",
    }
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
        section_score, _ = AtsScorer.evaluate_sections(resume_text, job_text)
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
    def _normalize_keyword_token(token: str) -> str:
        """Safely normalize regular English plurals & derivative tech tokens."""
        if token == "restful":
            return "rest"
        if token in _IRREGULAR_SINGULAR_MAP:
            return _IRREGULAR_SINGULAR_MAP[token]
        if token in _NON_PLURAL_TOKENS or len(token) <= 3:
            return token
        if token.endswith("ies") and len(token) > 4:
            return token[:-3] + "y"
        if token.endswith(("sses", "ches", "shes", "xes", "zes")) and len(token) > 5:
            return token[:-2]
        if (
            token.endswith("s")
            and not token.endswith(("ss", "us", "sis", "xis", "as", "os", "js", "ts", "ics"))
        ):
            return token[:-1]
        return token

    @staticmethod
    def _extract_keywords_with_display(text: str) -> dict[str, str]:
        """
        Extract normalized unique ATS keywords preserving preferred display forms.

        Preserves technical compounds (Spring Boot, Machine Learning, GitHub Actions,
        REST API), punctuated/dotted tokens (CI/CD, C++, C#, .NET, Node.js, Next.js,
        scikit-learn), uppercase 2-char acronyms (AI, ML, UI, UX, QA, DB, OS, S3),
        and context-guarded 1-char languages (Go, R, C).
        """
        if not text or not text.strip():
            return {}

        keywords: dict[str, str] = {}
        lower_chars = list(text.lower())
        orig_chars = list(text)

        # 1. Punctuated / compound / short technical tokens claim spans first
        masked_orig = "".join(orig_chars)
        for pattern, key, display in _SPECIAL_KEYWORD_PATTERNS:
            for match in pattern.finditer(masked_orig):
                span_group = next(
                    (g for g in range(1, (match.lastindex or 0) + 1) if match.group(g) is not None),
                    0,
                )
                matched_text = match.group(span_group)
                actual_key = matched_text.lower() if key == "__acronym__" else key
                actual_display = matched_text if display == "__acronym__" else display
                keywords.setdefault(actual_key, actual_display)
                for idx in range(match.start(span_group), match.end(span_group)):
                    if orig_chars[idx] != "\n":
                        orig_chars[idx] = " "
                        lower_chars[idx] = " "
                masked_orig = "".join(orig_chars)

        # 2. Safe 1-2 char language tokens via context-guarded skill extractor
        for skill in extract_skills(text):
            if skill in {"Go", "R", "C"}:
                keywords.setdefault(skill.lower(), skill)

        # 3. Remaining lexical tokens with stopword filtering and plural normalization
        masked_lower = "".join(lower_chars)
        for match in re.finditer(r"\b\w{3,}\b", masked_lower):
            raw = match.group(0)
            if raw.isdigit() or raw in STOPWORDS:
                continue
            norm = AtsScorer._normalize_keyword_token(raw)
            if norm in STOPWORDS or norm.isdigit():
                continue
            if norm not in keywords:
                start, end = match.span()
                raw_orig = text[start:end]
                display = raw_orig if any(ch.isupper() for ch in raw_orig) else raw
                keywords[norm] = display

        return keywords

    @staticmethod
    def _extract_keywords(text: str) -> set[str]:
        return set(AtsScorer._extract_keywords_with_display(text).keys())

    @staticmethod
    def _is_actionable_domain_keyword(norm: str, display: str) -> str | None:
        """Return clean display name if technical/domain signal, or None to filter prose."""
        normalized_compact = display.replace(".", "").lower()
        if (
            norm in _EDUCATIONAL_QUALIFICATION_TERMS
            or normalized_compact in _EDUCATIONAL_QUALIFICATION_TERMS
        ):
            return None
        if norm in _EXTRA_TECHNICAL_TOOLS:
            return _EXTRA_TECHNICAL_TOOLS[norm]
        if norm in _PRESERVED_COMPOUND_AND_SPECIAL_KEYS:
            return display
        if norm in _GENERIC_PROSE_RECOMMENDATION_WORDS:
            return None
        # Adverbs / comparative filler / generic participial prose
        if norm.endswith(("ly", "ous", "ive", "ful", "ing")):
            return None
        if _CAMEL_CASE_TECH_RE.match(display):
            return display
        upper_stem = (
            display[:-1].upper()
            if display.endswith("s") and display[:-1].isupper()
            else display.upper()
        )
        if upper_stem in _NON_TECH_ALL_CAPS:
            return None
        if _UPPER_TECH_CODE_RE.match(display):
            return display
        # Mixed-case or digit-containing tokens (e.g. FastAPI, OAuth2, Web3)
        if any(ch.isupper() or ch.isdigit() for ch in display):
            # Ignore simple sentence-initial Capitalized plain words (e.g. "Collaborate")
            if display.istitle():
                return None
            return display
        return None

    @staticmethod
    def missing_technical_keywords(
        resume: str,
        job: str,
        exclude: set[str] | None = None,
        limit: int = 5,
    ) -> list[str]:
        """Return prioritized missing technical/domain keywords present in *job*."""
        if not job or not job.strip():
            return []

        exclude_lower = {item.strip().lower() for item in (exclude or set()) if item.strip()}
        resume_kw = AtsScorer._extract_keywords(resume)
        resume_skills = {s.lower() for s in extract_skills(resume)}
        job_kw_display = AtsScorer._extract_keywords_with_display(job)

        def _already_covered(term_low: str, term_norm: str) -> bool:
            if term_low in resume_skills or term_low in resume_kw or term_norm in resume_kw:
                return True
            # RESTful / REST / API are satisfied if candidate already holds REST API
            if term_norm in {"rest", "api"} and (
                "rest api" in resume_kw or "rest api" in resume_skills
            ):
                return True
            return False

        missing: list[str] = []
        seen_lower: set[str] = set()

        # Priority 1: concrete technical skills detected in the JD
        for skill in extract_skills(job):
            s_low = skill.lower()
            s_norm = AtsScorer._normalize_keyword_token(s_low)
            if (
                _already_covered(s_low, s_norm)
                or s_low in exclude_lower
                or s_low in seen_lower
            ):
                continue
            seen_lower.add(s_low)
            missing.append(skill)
            if len(missing) >= limit:
                return missing

        # Priority 2: remaining concrete technical acronyms / compounds / named tech only
        for norm, display in job_kw_display.items():
            canonical_display = AtsScorer._is_actionable_domain_keyword(norm, display)
            if not canonical_display:
                continue
            d_low = canonical_display.lower()
            if (
                _already_covered(d_low, norm)
                or norm in exclude_lower
                or d_low in exclude_lower
                or norm in seen_lower
                or d_low in seen_lower
            ):
                continue
            seen_lower.add(norm)
            seen_lower.add(d_low)
            missing.append(canonical_display)
            if len(missing) >= limit:
                break

        return missing

    @staticmethod
    def _keyword_match_score(resume: str, job: str) -> int:
        """
        Compute normalized keyword overlap after filtering stopwords.

        Preserves technical compounds (Spring Boot, Machine Learning, REST API,
        GitHub Actions), punctuated/dotted terms (CI/CD, C++, C#, .NET, Node.js),
        2-char acronyms (AI, ML, UI, UX, QA, DB, OS, S3), safe singular/plural
        variations, and set deduplication.
        """
        job_words = AtsScorer._extract_keywords(job)
        if not job_words:
            return 0
        resume_words = AtsScorer._extract_keywords(resume)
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
        """Return canonical section names detected from standalone or inline headings."""
        if not resume or not resume.strip():
            return set()

        detected: set[str] = set()
        non_empty_lines = [ln.strip() for ln in resume.splitlines() if ln.strip()]

        for line in non_empty_lines:
            cleaned = AtsScorer._clean_heading_line(line)
            if not cleaned:
                continue
            matched = False
            if len(cleaned) <= 60:
                for canonical, pattern in _SECTION_HEADING_PATTERNS.items():
                    if pattern.match(cleaned):
                        detected.add(canonical)
                        matched = True
            if not matched and ":" in line and not _BULLETED_LINE_RE.match(line):
                prefix = AtsScorer._clean_heading_line(line.split(":", 1)[0])
                if (
                    prefix
                    and len(prefix) <= 45
                    and prefix.lower() not in _INLINE_SECTION_DISALLOWED
                ):
                    for canonical, pattern in _SECTION_HEADING_PATTERNS.items():
                        if pattern.match(prefix):
                            detected.add(canonical)

        # Preserve compact single-line keyword inputs like
        # "experience education skills summary objective projects"
        if not detected and len(non_empty_lines) == 1:
            tokens = re.findall(r"[a-z]+", non_empty_lines[0].lower())
            if tokens and all(tok in SECTION_HEADERS for tok in tokens):
                detected.update(tokens)

        return detected

    @staticmethod
    def _jd_match_requires_experience(match: re.Match[str]) -> bool:
        """Evaluate low/high year bounds across JD experience patterns."""
        low_str = match.group(1) or match.group(3) or match.group(5)
        high_str = match.group(2) or match.group(4) or match.group(6)
        if not low_str:
            return False
        low = int(low_str)
        if high_str is not None:
            high = int(high_str)
            # Entry-level ranges like 0-1 or 0-2 do not classify the JD as experienced;
            # ranges like 1-3 or 2-4 evaluate upper bound as requiring prior experience.
            return high >= 3 or (low >= 1 and high >= 2)
        return low >= 2

    @staticmethod
    def _has_fresher_resume_evidence(resume: str, detected: set[str]) -> bool:
        """
        Return True only when resume evidence concretely supports a fresher profile.

        Does NOT classify experienced candidates as freshers merely because their resume
        contains words like 'Bachelor' or 'Graduate' without recent graduation dates or
        explicit student/fresher signals.
        """
        if "experience" in detected or "education" not in detected or "projects" not in detected:
            return False

        years = [int(y) for y in _RESUME_YEAR_RE.findall(resume)]
        has_recent_grad_year = any(y >= _RECENT_GRAD_YEAR_MIN for y in years)
        has_old_only_years = bool(years) and not has_recent_grad_year and all(
            y <= _RECENT_GRAD_YEAR_MIN - 2 for y in years
        )

        if has_old_only_years:
            return False
        if _EXPLICIT_FRESHER_SIGNAL_RE.search(resume):
            return True
        if has_recent_grad_year and _GRAD_DEGREE_EVIDENCE_RE.search(resume):
            return True
        return False

    @staticmethod
    def evaluate_sections(resume: str, job_text: str = "") -> tuple[int, list[str]]:
        """
        Evaluate section completeness with fresher-aware Experience handling.

        Rules:
          - Summary and Objective count as one unified logical section ("Summary/Objective").
          - Internships and Training count toward Experience evidence; Projects stay distinct.
          - When the JD targets fresher/entry-level candidates OR does not explicitly require
            prior work experience and the resume demonstrates concrete fresher/recent-grad
            evidence (Education + Projects + recent graduation date or student/fresher signals),
            missing formal Experience is not penalized.
          - Experienced roles explicitly requiring work experience evaluate Experience normally.
        """
        if not resume or not resume.strip():
            return 0, [label for label, _ in _STANDARD_EXPERIENCED_GROUPS]

        detected = AtsScorer.detected_standard_sections(resume)
        if not detected:
            return 0, [label for label, _ in _STANDARD_EXPERIENCED_GROUPS]

        has_experience = "experience" in detected
        jd_has_text = bool(job_text and job_text.strip())
        has_seniority_cue = bool(
            jd_has_text and _JD_SENIORITY_EXPERIENCE_RE.search(job_text)
        )
        has_experienced_years = bool(
            jd_has_text
            and any(
                AtsScorer._jd_match_requires_experience(m)
                for m in _JD_EXPERIENCE_YEARS_RE.finditer(job_text)
            )
        )
        explicit_exp_signal = has_seniority_cue or has_experienced_years
        jd_is_fresher = bool(
            jd_has_text and not explicit_exp_signal and _JD_FRESHER_RE.search(job_text)
        )
        jd_requires_exp = explicit_exp_signal
        resume_is_fresher = AtsScorer._has_fresher_resume_evidence(resume, detected)

        # Apply fresher-aware rubric when the JD is explicitly entry/fresher,
        # or when experience requirements are omitted/unclear and resume proves fresher profile.
        use_fresher_rubric = (
            not has_experience
            and not jd_requires_exp
            and (jd_is_fresher or resume_is_fresher)
        )
        groups = _STANDARD_FRESHER_GROUPS if use_fresher_rubric else _STANDARD_EXPERIENCED_GROUPS

        present_count = 0
        missing_labels: list[str] = []
        for label, keys in groups:
            if any(k in detected for k in keys):
                present_count += 1
            else:
                missing_labels.append(label)

        score = int(present_count / len(groups) * 100)
        return score, missing_labels

    @staticmethod
    def _section_completeness_score(resume: str, job_text: str = "") -> int:
        """Return 0–100 based on standard and fresher-aware section completeness."""
        score, _ = AtsScorer.evaluate_sections(resume, job_text)
        return score

    @staticmethod
    def _is_numbered_section_heading(line: str) -> bool:
        """Return True if a numbered line like '1. Summary' is a section heading, not a bullet."""
        m = _NUMBERED_BULLET_LINE_RE.match(line)
        if not m:
            return False
        remainder = AtsScorer._clean_heading_line(m.group(1))
        if not remainder or len(remainder) > 60:
            return False
        if remainder.lower() in _NON_STANDARD_NUMBERED_HEADINGS:
            return True
        return any(pattern.match(remainder) for pattern in _SECTION_HEADING_PATTERNS.values())

    @staticmethod
    def _count_bullet_lines(resume: str) -> int:
        """Count genuine bullet/numbered list lines, excluding numbered section headings."""
        count = 0
        for line in resume.splitlines():
            if not BULLET_RE.match(line):
                continue
            if AtsScorer._is_numbered_section_heading(line):
                continue
            count += 1
        return count

    @staticmethod
    def _format_score(resume: str) -> int:
        """
        Score structure and formatting quality using bullet and non-empty line signals.

        Rubric (baseline = 0):
          Bullet / numbered list points:
            2+  items → +20
            5+  items → +40  (replaces +20)
            10+ items → +60  (replaces +40)
          Non-empty content lines:
            10+ lines → +20
            20+ lines → +40  (replaces +20)
          Cap: 100
        """
        if not resume or not resume.strip():
            return 0

        bullet_lines = AtsScorer._count_bullet_lines(resume)
        line_count = sum(1 for ln in resume.splitlines() if ln.strip())

        if bullet_lines >= 10:
            bullet_score = 60
        elif bullet_lines >= 5:
            bullet_score = 40
        elif bullet_lines >= 2:
            bullet_score = 20
        else:
            bullet_score = 0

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
        Score lexical word count relative to the ideal 300–900 word range.

        Handles Unicode letters and keeps dotted/hyphenated technical tokens intact.
        - Empty / zero lexical words → 0
        - In range  [300, 900]       → 100
        - Below 300 (non-empty)      → linear scale down to floor 20
        - Above 900                  → linear scale down to floor 50
        """
        if not resume or not resume.strip():
            return 0
        word_count = len(_LENGTH_WORD_RE.findall(resume))
        if word_count == 0:
            return 0
        if 300 <= word_count <= 900:
            return 100
        elif word_count < 300:
            return max(int(word_count / 300 * 100), 20)
        else:
            return max(100 - int((word_count - 900) / 10), 50)
