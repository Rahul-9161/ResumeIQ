"""
Application-wide constants for ResumeIQ AI Service.

Centralises:
  - SKILLS_TAXONOMY   : canonical display names for known skills
  - STOPWORDS         : common words excluded from ATS keyword matching
  - extract_skills()  : two-phase skill extractor that preserves technical casing
"""

import re

# ---------------------------------------------------------------------------
# Skills taxonomy
# Key  : lower-case match token (or the display name itself when unambiguous)
# Value: canonical display casing returned to callers
# Multi-word keys use a single space between words.
# ---------------------------------------------------------------------------
SKILLS_TAXONOMY: dict[str, str] = {
    # Languages
    "python": "Python",
    "java": "Java",
    "javascript": "JavaScript",
    "typescript": "TypeScript",
    "kotlin": "Kotlin",
    "swift": "Swift",
    "rust": "Rust",
    "scala": "Scala",
    "ruby": "Ruby",
    "php": "PHP",
    "perl": "Perl",
    "matlab": "MATLAB",
    "bash": "Bash",
    "shell": "Shell",
    "groovy": "Groovy",
    "dart": "Dart",
    "lua": "Lua",
    "haskell": "Haskell",
    "elixir": "Elixir",
    "clojure": "Clojure",
    "fortran": "Fortran",
    "cobol": "COBOL",
    "assembly": "Assembly",
    # Web / Frontend
    "react": "React",
    "react.js": "React",
    "reactjs": "React",
    "angular": "Angular",
    "vue": "Vue",
    "vue.js": "Vue.js",
    "next.js": "Next.js",
    "nextjs": "Next.js",
    "next js": "Next.js",
    "nuxt.js": "Nuxt.js",
    "svelte": "Svelte",
    "html": "HTML",
    "css": "CSS",
    "sass": "Sass",
    "tailwind": "Tailwind CSS",
    "tailwind css": "Tailwind CSS",
    "bootstrap": "Bootstrap",
    "webpack": "Webpack",
    "vite": "Vite",
    "graphql": "GraphQL",
    "redux": "Redux",
    "jquery": "jQuery",
    # Backend / Frameworks
    "spring": "Spring",
    "spring boot": "Spring Boot",
    "spring security": "Spring Security",
    "django": "Django",
    "flask": "Flask",
    "fastapi": "FastAPI",
    "express": "Express",
    "express.js": "Express.js",
    "node.js": "Node.js",
    "nodejs": "Node.js",
    "node js": "Node.js",
    "nestjs": "NestJS",
    "rails": "Rails",
    "laravel": "Laravel",
    "asp.net": "ASP.NET",
    "hibernate": "Hibernate",
    "jpa": "JPA",
    "mybatis": "MyBatis",
    "graphene": "Graphene",
    "sqlalchemy": "SQLAlchemy",
    "pydantic": "Pydantic",
    # Databases
    "sql": "SQL",
    "nosql": "NoSQL",
    "postgresql": "PostgreSQL",
    "postgres": "PostgreSQL",
    "mysql": "MySQL",
    "mariadb": "MariaDB",
    "sqlite": "SQLite",
    "mongodb": "MongoDB",
    "redis": "Redis",
    "cassandra": "Cassandra",
    "elasticsearch": "Elasticsearch",
    "dynamodb": "DynamoDB",
    "oracle": "Oracle",
    "mssql": "MSSQL",
    "neo4j": "Neo4j",
    "influxdb": "InfluxDB",
    "couchdb": "CouchDB",
    "firebase": "Firebase",
    "supabase": "Supabase",
    "pgvector": "pgvector",
    # Cloud / DevOps
    "aws": "AWS",
    "gcp": "GCP",
    "azure": "Azure",
    "docker": "Docker",
    "kubernetes": "Kubernetes",
    "k8s": "Kubernetes",
    "terraform": "Terraform",
    "ansible": "Ansible",
    "jenkins": "Jenkins",
    "github actions": "GitHub Actions",
    "gitlab ci": "GitLab CI",
    "circleci": "CircleCI",
    "travis ci": "Travis CI",
    "helm": "Helm",
    "linux": "Linux",
    "ubuntu": "Ubuntu",
    "nginx": "Nginx",
    "apache": "Apache",
    "serverless": "Serverless",
    "s3": "S3",
    # ML / AI
    "machine learning": "Machine Learning",
    "deep learning": "Deep Learning",
    "nlp": "NLP",
    "natural language processing": "NLP",
    "computer vision": "Computer Vision",
    "tensorflow": "TensorFlow",
    "pytorch": "PyTorch",
    "keras": "Keras",
    "scikit-learn": "scikit-learn",
    "scikit learn": "scikit-learn",
    "sklearn": "scikit-learn",
    "hugging face": "Hugging Face",
    "transformers": "Transformers",
    "bert": "BERT",
    "gpt": "GPT",
    "llm": "LLM",
    "langchain": "LangChain",
    "openai": "OpenAI",
    "gemini": "Gemini",
    "xgboost": "XGBoost",
    "lightgbm": "LightGBM",
    "pandas": "Pandas",
    "numpy": "NumPy",
    "scipy": "SciPy",
    "matplotlib": "Matplotlib",
    "seaborn": "Seaborn",
    "plotly": "Plotly",
    "opencv": "OpenCV",
    # Messaging / Streaming
    "kafka": "Kafka",
    "rabbitmq": "RabbitMQ",
    "activemq": "ActiveMQ",
    "celery": "Celery",
    "redis streams": "Redis Streams",
    # Architecture / Patterns
    "microservices": "Microservices",
    "microservice": "Microservices",
    "restful api": "REST API",
    "restful apis": "REST API",
    "rest apis": "REST API",
    "rest api": "REST API",
    "apis": "API",
    "api": "API",
    "grpc": "gRPC",
    "websocket": "WebSocket",
    "event-driven": "Event-Driven",
    "ci/cd": "CI/CD",
    "cicd": "CI/CD",
    "ci cd": "CI/CD",
    "devops": "DevOps",
    "agile": "Agile",
    "scrum": "Scrum",
    "tdd": "TDD",
    "bdd": "BDD",
    "design patterns": "Design Patterns",
    # Tools / Misc
    "git": "Git",
    "github": "GitHub",
    "gitlab": "GitLab",
    "bitbucket": "Bitbucket",
    "jira": "Jira",
    "confluence": "Confluence",
    "postman": "Postman",
    "swagger": "Swagger",
    "openapi": "OpenAPI",
    "pytest": "Pytest",
    "jwt": "JWT",
    "oauth": "OAuth",
    "oauth2": "OAuth2",
    "saml": "SAML",
    "ldap": "LDAP",
    "maven": "Maven",
    "gradle": "Gradle",
    "npm": "npm",
    "yarn": "Yarn",
    "pnpm": "pnpm",
    "pip": "pip",
    "poetry": "Poetry",
}

# ---------------------------------------------------------------------------
# Context-guarded & special-cased skills (case-sensitive or contextual).
# Each entry is (compiled_regex, canonical_name).
# ORDER MATTERS: longer / more specific patterns must come first.
# ---------------------------------------------------------------------------
_SPECIAL_SKILLS: list[tuple[re.Pattern[str], str]] = [
    # Case-insensitive unambiguous C++ / C# patterns (run before bare "C")
    (re.compile(r"\bc\+\+(?:\d{2})?(?!\w)", re.IGNORECASE), "C++"),
    (re.compile(r"\bc#(?!\w)", re.IGNORECASE), "C#"),
    # .NET (case-sensitive to avoid matching domains like example.net;
    # ASP.NET from SKILLS_TAXONOMY masks ASP.NET spans beforehand)
    (re.compile(r"(?<![A-Za-z0-9\-/])\.NET\b"), ".NET"),
    # Context-guarded ambiguous terms
    (re.compile(r"\bRESTful\b", re.IGNORECASE), "REST"),
    (
        re.compile(
            r"\bREST\b|(?i:\bREST\s+(?:architecture|endpoints?|services?|clients?|principles?|interface)\b)"
        ),
        "REST",
    ),
    (
        re.compile(
            r"\b(LESS)\b|(?i:\bCSS\b.{0,20}\b(LESS)\b|\b(LESS)\s+CSS\b|\bSass\s*[/,&]\s*(Less)\b|\b(Less)\s*[/,&]\s*Sass\b|\b(Less\.js)\b)"
        ),
        "LESS",
    ),
    (
        re.compile(r"\bSOLID\b|(?i:\bsolid\s+(?:design\s+)?principles?\b)"),
        "SOLID",
    ),
    (
        re.compile(
            r"(?i:\bAWS\s+(Lambda)\b)|\b(Lambda)\b(?![ \t]+(?i:expression|expressions|calculus|operator|syntax)\b)"
        ),
        "Lambda",
    ),
    # Web only in explicit technical/list contexts (not prose like "web app")
    (
        re.compile(r"(?:(?<=^)|(?<=[:,/|•\n]))[ \t]*Web(?=[ \t]*(?:[,/|]|$|\n))"),
        "Web",
    ),
    # "Go" / "Golang" — rejects English verb phrases like "Go above and beyond"
    (re.compile(r"\bGolang\b", re.IGNORECASE), "Go"),
    (
        re.compile(
            r"\bGo\b(?![ \t\-]+(?:above|ahead|around|away|back|before|beyond|down|far|"
            r"for|forward|getter|green|here|in|into|live|long|now|off|on|out|over|"
            r"slow|solo|there|through|to|together|towards?|under|up|wrong)\b)"
        ),
        "Go",
    ),
    # "R" — rejects R&D, keyboard shortcuts (Ctrl+R), R-squared
    (
        re.compile(
            r"(?<![\w+&])\bR\b(?!\s*&\s*D\b)"
            r"(?![ \t]*[-–][ \t]*(?:squared|value|rated)\b)"
        ),
        "R",
    ),
    # Bare "C" — rejects hyphenated names (Objective-C, USB-C, C-suite), C++/C#
    (
        re.compile(r"(?<![\w+&-])\bC\b(?![+#-])"),
        "C",
    ),
]

_NON_SKILL_C_PREFIX_RE = re.compile(
    r"(?:\b(?:series|section|grade|plan|option|track|schedule|vitamin|exhibit|"
    r"appendix|part|class|phase|category|type|tier|level)|ctrl\+|alt\+)\s+$",
    re.IGNORECASE,
)
_LAMBDA_PROSE_PREFIX_RE = re.compile(
    r"\b(?:python|java|c\+\+|anonymous)\s+$",
    re.IGNORECASE,
)
_INITIAL_FIRST_NAME_RE = re.compile(r"\b[A-Z][a-z]{1,20}[ \t]+$")
_INITIAL_LAST_NAME_RE = re.compile(r"\.[ \t]+[A-Z][a-z]{1,20}\b")


def _is_person_initial(text: str, start: int, end: int) -> bool:
    """Return True when single letter at [start:end] is a middle initial like 'John R. Smith'."""
    return bool(
        _INITIAL_FIRST_NAME_RE.search(text[:start])
        and _INITIAL_LAST_NAME_RE.match(text[end:])
    )

# ---------------------------------------------------------------------------
# Stopwords excluded from ATS keyword matching.
# DELIBERATELY excludes known technical abbreviations and tools.
# ---------------------------------------------------------------------------
STOPWORDS: frozenset[str] = frozenset(
    {
        # Articles / conjunctions / prepositions
        "the", "and", "for", "are", "was", "were", "has", "have", "had",
        "been", "will", "with", "that", "this", "from", "they", "you",
        "not", "but", "can", "its", "our", "your", "their", "who", "what",
        "when", "where", "how", "all", "any", "both", "each", "few",
        "more", "most", "other", "some", "such", "than", "too", "very",
        "just", "also", "into", "over", "then", "here", "there", "about",
        "above", "below", "across", "within", "without", "between", "through",
        "during", "around", "including", "related", "various", "multiple",
        # Generic resume / JD words that carry no skill signal
        "work", "working", "works", "worked", "team", "teams", "able", "good",
        "well", "best", "high", "new", "use", "used", "using", "build", "built",
        "building", "make", "made", "help", "helping", "need", "want", "must",
        "should", "would", "could", "may", "might", "shall", "own", "set",
        "per", "etc", "via", "plus", "pro", "max", "min", "day", "days",
        "year", "years", "month", "months", "time", "type", "fast", "easy",
        "real", "true", "false", "open", "close", "large", "small", "big",
        "long", "short", "strong", "right", "left", "back", "top", "end",
        "key", "base", "data", "ensure", "ensuring", "excellent", "written",
        "verbal", "proven", "demonstrated", "motivated", "enthusiast",
        "familiar", "proficient", "ideal", "ideally", "equivalent",
        # Soft-skills / generic verbs & HR boilerplate (not technical)
        "skills", "skill", "experience", "knowledge", "ability",
        "familiarity", "understanding", "exposure", "background",
        "degree", "bachelor", "master", "university", "college",
        "company", "companies", "position", "positions", "role", "roles",
        "job", "jobs", "candidate", "candidates", "looking", "seeking",
        "join", "hire", "hiring", "offer", "salary", "benefit", "benefits",
        "location", "remote", "onsite", "hybrid", "required", "requirement",
        "requirements", "preferred", "qualification", "qualifications",
        "responsibility", "responsibilities", "duty", "duties", "overview",
        "summary", "description", "bonus", "opportunity", "opportunities",
        "equal", "employer", "apply", "minimum", "communication",
        "problem", "solving", "teamwork", "adaptability", "hands",
    }
)


def _compile_taxonomy_pattern(key: str) -> re.Pattern[str]:
    """Compile a boundary-aware case-insensitive pattern for a taxonomy key."""
    if " " in key:
        body = r"\s+".join(re.escape(part) for part in key.split())
    else:
        body = re.escape(key)
    return re.compile(rf"\b{body}\b")


_COMPILED_TAXONOMY: list[tuple[str, re.Pattern[str], str]] = [
    (key, _compile_taxonomy_pattern(key), SKILLS_TAXONOMY[key])
    for key in sorted(SKILLS_TAXONOMY.keys(), key=len, reverse=True)
]


def _mask_span(chars: list[str], start: int, end: int) -> None:
    """Replace matched span indices with spaces to prevent overlapping sub-matches."""
    for idx in range(start, end):
        if chars[idx] != "\n":
            chars[idx] = " "


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def extract_skills(text: str) -> list[str]:
    """
    Extract known technical skills from *text* using occurrence-aware span masking.

    Order of precedence:
      1. Multi-word and longer compound taxonomy keys (longest-first with word
         boundaries) mask matched spans so shorter constituent tokens (e.g.
         "REST" / "API" inside "REST API") are not emitted from the same span,
         while separate standalone occurrences remain detectable.
      2. Context-guarded and case-sensitive special patterns (C++, C#, .NET,
         ambiguous short/English-word tokens like LESS, REST, SOLID, Lambda,
         Web, Go, R, C) inspect remaining unmasked spans.

    Returns a *sorted*, *deduplicated* list of canonical display names.
    """
    if not text or not text.strip():
        return []

    found: set[str] = set()
    orig_chars = list(text)
    lower_chars = list(text.lower())

    def _apply_taxonomy(min_len: int, max_len: int | None = None) -> None:
        masked_lower = "".join(lower_chars)
        for key, pattern, canonical in _COMPILED_TAXONOMY:
            if len(key) < min_len or (max_len is not None and len(key) > max_len):
                continue
            for match in pattern.finditer(masked_lower):
                found.add(canonical)
                _mask_span(orig_chars, match.start(), match.end())
                _mask_span(lower_chars, match.start(), match.end())
                masked_lower = "".join(lower_chars)

    # Multi-word & longer compound tokens (>= 5 chars, including ASP.NET, Spring Boot,
    # REST API, Express.js, GitHub Actions, Tailwind CSS) claim their spans first.
    _apply_taxonomy(min_len=5)

    # Special/contextual patterns inspect remaining spans cleanly (.NET after ASP.NET,
    # C++/C# before C, Go/R/C/LESS/REST/SOLID/Lambda/Web with context guards).
    masked_orig = "".join(orig_chars)
    for pattern, canonical in _SPECIAL_SKILLS:
        for match in pattern.finditer(masked_orig):
            if canonical in {"C", "R"} and _is_person_initial(
                text, match.start(), match.end()
            ):
                continue
            if canonical == "C" and _NON_SKILL_C_PREFIX_RE.search(text[: match.start()]):
                continue
            if canonical == "Lambda" and _LAMBDA_PROSE_PREFIX_RE.search(text[: match.start()]):
                continue
            found.add(canonical)
            # If the regex captured a sub-group (e.g. Lambda after 'AWS '), mask only the
            # target skill group so the leading prefix ('AWS') remains extractable.
            span_group = next(
                (g for g in range(1, (match.lastindex or 0) + 1) if match.group(g) is not None),
                0,
            )
            _mask_span(orig_chars, match.start(span_group), match.end(span_group))
            _mask_span(lower_chars, match.start(span_group), match.end(span_group))
            masked_orig = "".join(orig_chars)

    # Short remaining taxonomy keys (< 5 chars: e.g. Git, SQL, AWS, API, CSS, Vue)
    _apply_taxonomy(min_len=1, max_len=4)

    return sorted(found)


# ---------------------------------------------------------------------------
# Certification extraction (shared by ResumeParser and JobParser)
# Stops before conjunctions ("or", "and") and punctuation so multiple
# certifications on one line (e.g. "AWS Certified Solutions Architect or CKA")
# are captured individually rather than merged into one string.
# ---------------------------------------------------------------------------
_CERT_WORD = r"(?:(?!\bor\b|\band\b)[\w+.-])+"
CERT_RE = re.compile(
    rf"""\b(?:
        AWS\s+Certified(?:\s+{_CERT_WORD}){{1,4}}
        |Google\s+(?:Cloud\s+)?Certified(?:\s+{_CERT_WORD}){{1,4}}
        |Microsoft\s+Certified(?:\s+{_CERT_WORD}){{1,4}}
        |Azure\s+(?:Solutions?\s+Architect|Developer|Administrator|DevOps(?:\s+{_CERT_WORD}){{0,2}})
        |Certified\s+(?:Kubernetes(?:\s+{_CERT_WORD}){{0,3}}|Scrum(?:\s+{_CERT_WORD}){{0,3}}|Data(?:\s+{_CERT_WORD}){{0,3}}|Cloud(?:\s+{_CERT_WORD}){{0,3}})
        |PMP|CISSP|CISM|CISA|CEH|OSCP|CPA|CFA|CKA|CKAD
        |CompTIA\s+[\w+]+
        |Oracle\s+Certified(?:\s+{_CERT_WORD}){{1,4}}
        |Terraform\s+Associate
        |Professional\s+Scrum\s+Master
        |PMI-ACP
    )\b""",
    re.IGNORECASE | re.VERBOSE,
)


def extract_certifications(text: str) -> list[str]:
    """Extract and deduplicate known certification names preserving order."""
    if not text or not text.strip():
        return []
    found = CERT_RE.findall(text)
    seen: set[str] = set()
    result: list[str] = []
    for cert in found:
        cleaned = re.sub(r"\s+", " ", cert).strip(" .,:;")
        if cleaned and cleaned.lower() not in seen:
            seen.add(cleaned.lower())
            result.append(cleaned)
    return result


