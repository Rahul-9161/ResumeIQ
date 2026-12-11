"""
Application-wide constants for ResumeIQ AI Service.

Centralises:
  - SKILLS_TAXONOMY   : canonical display names for known skills
  - STOPWORDS         : common words excluded from ATS keyword matching
  - extract_skills()  : two-phase skill extractor that preserves technical casing
"""

import re
from typing import List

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
    "angular": "Angular",
    "vue": "Vue",
    "vue.js": "Vue.js",
    "next.js": "Next.js",
    "nuxt.js": "Nuxt.js",
    "svelte": "Svelte",
    "html": "HTML",
    "css": "CSS",
    "sass": "Sass",
    "less": "LESS",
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
    "nestjs": "NestJS",
    "rails": "Rails",
    "laravel": "Laravel",
    "asp.net": "ASP.NET",
    "hibernate": "Hibernate",
    "jpa": "JPA",
    "mybatis": "MyBatis",
    "graphene": "Graphene",
    # Databases
    "sql": "SQL",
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
    "lambda": "Lambda",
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
    "rest": "REST",
    "rest api": "REST API",
    "api": "API",
    "grpc": "gRPC",
    "websocket": "WebSocket",
    "event-driven": "Event-Driven",
    "ci/cd": "CI/CD",
    "devops": "DevOps",
    "agile": "Agile",
    "scrum": "Scrum",
    "tdd": "TDD",
    "bdd": "BDD",
    "solid": "SOLID",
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
    "web": "Web",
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
# Special-cased skills that require exact/case-sensitive matching.
# Each entry is (compiled_regex, canonical_name).
# ORDER MATTERS: longer / more specific patterns must come first.
# ---------------------------------------------------------------------------
_SPECIAL_SKILLS: list[tuple[re.Pattern[str], str]] = [
    # Must be before bare "C" / bare "C" checks
    (re.compile(r"\bC\+\+"), "C++"),
    (re.compile(r"\bC#"), "C#"),
    (re.compile(r"\.NET\b"), ".NET"),
    # "Go" – capital G only; avoids "go ahead", "going", etc.
    (re.compile(r"\bGo\b"), "Go"),
    # "R" – capital R only as a standalone word; avoids "are", "or", etc.
    (re.compile(r"\bR\b"), "R"),
    # Bare "C" – after C++ / C# so we don't double-match
    (re.compile(r"\bC\b(?![+#])"), "C"),
]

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
        "just", "also", "into", "over", "then", "here", "there",
        # Generic resume / JD words that carry no skill signal
        "work", "team", "able", "good", "well", "best", "high", "new",
        "use", "used", "using", "build", "built", "make", "made",
        "help", "need", "want", "must", "should", "would", "could",
        "may", "might", "shall", "own", "set", "per", "etc", "via",
        "plus", "pro", "max", "min", "day", "year", "time", "type",
        "fast", "easy", "real", "true", "false", "open", "close",
        "large", "small", "big", "long", "short", "strong", "right",
        "left", "back", "top", "end", "key", "base", "data",
        # Soft-skills / generic verbs (not technical)
        "skills", "skill", "experience", "knowledge", "ability",
        "familiarity", "understanding", "exposure", "background",
        "degree", "bachelor", "master", "university", "college",
        "company", "position", "role", "job", "candidate", "looking",
        "join", "hire", "offer", "salary", "benefit", "location",
        "remote", "onsite", "hybrid",
    }
)

# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def extract_skills(text: str) -> List[str]:
    """
    Extract known technical skills from *text* using a two-phase approach.

    Phase 1 – case-sensitive special patterns:
        Handles ambiguous single/short tokens (C, C++, C#, .NET, Go, R)
        that cannot be detected reliably with case-insensitive word boundaries.

    Phase 2 – case-insensitive word-boundary matching:
        Multi-word skills first (e.g. "Spring Boot") then single-word skills,
        to avoid a single-word match shadowing its multi-word variant.

    Returns a *sorted*, *deduplicated* list of canonical display names.
    """
    found: set[str] = set()

    # --- Phase 1: special-case exact patterns (applied to original text) ---
    for pattern, canonical in _SPECIAL_SKILLS:
        if pattern.search(text):
            found.add(canonical)

    # --- Phase 2: taxonomy lookup on lower-cased text ---
    text_lower = text.lower()

    # Sort keys by descending length so multi-word keys are matched first
    keys_by_len = sorted(SKILLS_TAXONOMY.keys(), key=len, reverse=True)

    for key in keys_by_len:
        canonical = SKILLS_TAXONOMY[key]
        if canonical in found:
            # Already captured (possibly from Phase 1 or a longer match)
            continue
        # Use word-boundary matching for single-word keys; substring for multi-word
        if " " in key:
            if key in text_lower:
                found.add(canonical)
        else:
            # \b word-boundary; re.escape handles dots in keys like "node.js"
            pattern = r"\b" + re.escape(key) + r"\b"
            if re.search(pattern, text_lower):
                found.add(canonical)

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


def extract_certifications(text: str) -> List[str]:
    """Extract and deduplicate known certification names preserving order."""
    if not text or not text.strip():
        return []
    found = CERT_RE.findall(text)
    seen: set[str] = set()
    result: List[str] = []
    for cert in found:
        cleaned = re.sub(r"\s+", " ", cert).strip(" .,:;")
        if cleaned and cleaned.lower() not in seen:
            seen.add(cleaned.lower())
            result.append(cleaned)
    return result


