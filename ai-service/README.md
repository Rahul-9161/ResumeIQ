# 🧠 ResumeIQ – AI Microservice

[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12%20%7C%203.13-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.109+-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PyTorch](https://img.shields.io/badge/PyTorch-2.1+-EE4C2C?style=for-the-badge&logo=pytorch&logoColor=white)](https://pytorch.org/)
[![HuggingFace](https://img.shields.io/badge/Sentence--Transformers-all--MiniLM--L6--v2-FFD21E?style=for-the-badge&logo=huggingface&logoColor=black)](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)
[![Pydantic](https://img.shields.io/badge/Pydantic-v2-E92063?style=for-the-badge&logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)
[![Ruff](https://img.shields.io/badge/Linter-Ruff-D7FF64?style=for-the-badge&logo=ruff&logoColor=black)](https://docs.astral.sh/ruff/)

The **ResumeIQ AI Microservice** is a high-performance, asynchronous NLP and machine learning service built with FastAPI. It performs document parsing, semantic text matching, Applicant Tracking System (ATS) compatibility evaluation, skill-gap analysis, and embedding generation for the ResumeIQ Career Intelligence Platform.

---

## 📑 Table of Contents

- [Architecture & Design](#-architecture--design)
- [Technology Stack](#-technology-stack)
- [Directory Structure](#-directory-structure)
- [Installation & Setup](#-installation--setup)
- [Environment Configuration](#-environment-configuration)
- [Running the Service](#-running-the-service)
- [Running Tests](#-running-tests)
- [API Documentation](#-api-documentation)
- [Security & Validation](#-security--validation)
- [Known Limitations](#-known-limitations)

---

## 🏛️ Architecture & Design

The AI microservice is designed as a stateless, internal worker service called by the Java Spring Boot main backend.

```
┌─────────────────────┐       REST / JSON        ┌────────────────────────┐
│  Java Spring Boot   │─────────────────────────▶│    FastAPI AI Service  │
│    Main Backend     │◀─────────────────────────│       (Port 8000)      │
│  (Orchestration)    │   X-API-Key Authorized   └───────────┬────────────┘
└─────────────────────┘                                      │
                                        ┌────────────────────┴───────────────────┐
                                        │                                        │
                             ┌──────────▼───────────┐                ┌───────────▼───────────┐
                             │  Async Event Loop    │                │  ThreadPoolExecutor   │
                             │  (FastAPI / Starlette)│               │  (Bounded CPU Pool)   │
                             └──────────┬───────────┘                └───────────┬───────────┘
                                        │                                        │
                                        │ Offload CPU blocking work              │
                                        └───────────────────────────────────────▶│
                                                                                 ├─ PDF Extraction
                                                                                 ├─ Sentence Transformers
                                                                                 ├─ ATS Scorer & Set Math
                                                                                 └─ Skill Gap Classifier
```

### Architectural Highlights

1. **Non-blocking Async Offloading (`run_in_thread`)**:
   - Machine learning inference (`model.encode`), PDF parsing, and regex tokenisation are CPU-bound.
   - All CPU-heavy tasks are offloaded to a dedicated `ThreadPoolExecutor` via `app.core.executor.run_in_thread`.
   - PyTorch releases the Python GIL during low-level BLAS/LAPACK matrix multiplications, allowing true multi-threaded parallel execution across CPU cores without process duplication.
2. **Thread-Safe Model Management**:
   - `ModelManager` employs double-checked locking with a thread lock to ensure the 90 MB transformer model is loaded once and only once during container startup. Fast-path reads remain lock-free.
3. **Streaming Upload Guard (`UploadSizeLimitMiddleware`)**:
   - An ASGI middleware checks HTTP `Content-Length` headers and monitors streaming chunk sizes, rejecting oversized requests with HTTP 413 *before* allocating memory buffers.
4. **Magic-Byte Signature Verification**:
   - Uploaded files are inspected for real magic bytes (`%PDF` signature) rather than trusting client-supplied MIME types or file extensions.

---

## 🛠️ Technology Stack

| Component | Library / Tool | Purpose |
|---|---|---|
| **Web Framework** | FastAPI 0.109+ / Starlette | High-performance async ASGI web framework |
| **Server** | Uvicorn (uvloop + httptools) | Production-grade ASGI web server |
| **Data Validation** | Pydantic v2 & Pydantic-Settings | Request/response schemas, environment configuration |
| **Embedding Model** | `sentence-transformers/all-MiniLM-L6-v2` | 384-dimensional dense semantic text embeddings |
| **Deep Learning** | PyTorch 2.1+ | Tensor computations and vector inference |
| **Document Parsing** | pdfplumber & PyPDF2 | PDF layout and text extraction with fallback |
| **Vector Similarity** | scikit-learn / NumPy | Cosine similarity computations |
| **Generative AI** | Google Gemini API (`google-generativeai`) | Generative career recommendations |
| **Testing & Quality** | Pytest, AnyIO, Ruff | 214 unit/integration tests and automated linting |

---

## 📂 Directory Structure

```
ai-service/
├── app/
│   ├── __init__.py
│   ├── main.py                     # FastAPI application factory & lifecycle
│   ├── config.py                   # Pydantic-settings configuration & validators
│   ├── constants.py                # Skills taxonomy (130+), stopwords & regexes
│   │
│   ├── api/
│   │   ├── __init__.py
│   │   └── v1/
│   │       ├── __init__.py         # API v1 aggregator router
│   │       ├── analyze.py          # /api/v1/analyze/ and /api/v1/analyze/full endpoints
│   │       ├── embed.py            # /api/v1/embed/ (Dense vector embeddings)
│   │       └── parse.py            # /api/v1/parse/ (Resume & job description parsing)
│   │
│   ├── core/
│   │   ├── __init__.py
│   │   ├── executor.py             # Shared ThreadPoolExecutor & run_in_thread helper
│   │   ├── file_validator.py       # Magic-byte detection (%PDF, DOCX) & size/type guard
│   │   ├── middleware.py           # UploadSizeLimitMiddleware (streaming 413 guard)
│   │   ├── model_manager.py        # Thread-safe double-checked ModelManager
│   │   └── security.py             # X-API-Key service authentication
│   │
│   ├── schemas/
│   │   ├── __init__.py
│   │   ├── analyze.py              # AnalysisResponse, FullAnalysisResponse & detail schemas
│   │   ├── embed.py                # EmbedRequest, EmbedResponse schemas
│   │   └── parse.py                # ResumeParseResponse, JobParseResponse schemas
│   │
│   └── services/
│       ├── __init__.py
│       ├── analysis_pipeline.py    # End-to-end async orchestration for /analyze/full
│       ├── ats_scorer.py           # ATS scoring algorithm (keyword, format, sections)
│       ├── document_extractor.py   # Unified PDF/DOCX extraction dispatcher
│       ├── docx_extractor.py       # Stdlib OOXML DOCX text extractor
│       ├── job_parser.py           # Job requirements, title, edu & skill classification
│       ├── pdf_extractor.py        # pdfplumber + PyPDF2 text extraction pipeline
│       ├── recommendation_engine.py# Grounded resume improvement recommendation builder
│       ├── resume_parser.py        # Resume section & structured data extractor
│       ├── semantic_matcher.py     # Embedding cosine similarity matcher
│       └── skill_gap_analyzer.py   # Skill gap & matching algorithm
│
├── tests/
│   ├── __init__.py
│   ├── test_analyze_full.py        # Integrated /analyze/full & backward-compat tests
│   ├── test_api_endpoints.py       # API integration, validation, concurrency & CORS
│   ├── test_ats_scorer.py          # ATS scoring methodology & normalization tests
│   ├── test_config.py              # Configuration & environment variable tests
│   ├── test_constants.py           # Skill taxonomy, casing & stopword tests
│   ├── test_docx_extractor.py      # DOCX OOXML extraction & dispatcher tests
│   ├── test_executor.py            # ThreadPoolExecutor flexibility & concurrency tests
│   ├── test_file_validator.py      # Magic-byte detection unit tests
│   ├── test_job_parser.py          # Job description parsing & classification tests
│   ├── test_model_manager.py       # ModelManager thread safety & concurrency tests
│   ├── test_resume_parser.py       # Resume parsing & no-fabrication tests
│   └── test_skill_gap_analyzer.py  # Skill gap set mathematics tests
│
├── .env.example                    # Sample environment configuration template
├── Dockerfile                      # Production container definition
├── pyproject.toml                  # PEP 621 package metadata & tool configs (Ruff, Pytest)
├── requirements.txt                # Pinned production and development dependencies
└── README.md                       # Microservice documentation
```

---

## 🚀 Installation & Setup

### Prerequisites

- **Python 3.11, 3.12, or 3.13**
- **pip** and **virtualenv**

### 1. Create a Virtual Environment

```bash
cd ai-service
python -m venv .venv

# On Linux/macOS:
source .venv/bin/activate

# On Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
```

### 2. Install Dependencies

```bash
# Production and testing dependencies:
pip install -r requirements.txt

# Or install editable package with dev dependencies:
pip install -e ".[dev]"
```

---

## ⚙️ Environment Configuration

Create a `.env` file in the `ai-service/` directory based on `.env.example`:

```bash
cp .env.example .env
```

| Variable | Default Value | Description |
|---|---|---|
| `AI_SERVICE_API_KEY` | `internal-dev-key` | Shared secret header (`X-API-Key`) expected from Spring Boot |
| `ENVIRONMENT` | `development` | Deployment environment (`development`, `staging`, `production`) |
| `LOG_LEVEL` | `INFO` | Logging level (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`) |
| `MODEL_NAME` | `all-MiniLM-L6-v2` | Sentence-transformer Hugging Face model identifier |
| `EMBEDDING_DIMENSION`| `384` | Embedding vector output dimension |
| `GEMINI_API_KEY` | `""` | Google Gemini API key for career recommendations |
| `GEMINI_MODEL` | `gemini-pro` | Gemini model variant |
| `MAX_UPLOAD_SIZE_MB` | `10` | Maximum upload size permitted (1 to 100 MB) |
| `ALLOWED_ORIGINS` | `http://localhost:3000,http://localhost:8080` | Comma-separated list of permitted CORS origins |
| `EXECUTOR_MAX_WORKERS`| `4` | Worker threads in the internal CPU `ThreadPoolExecutor` |

---

## 🏃 Running the Service

### Development Mode (with hot-reload)

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### Production Mode

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2 --loop uvloop --http httptools
```

The interactive OpenAPI documentation will be available at:
- **Swagger UI**: `http://localhost:8000/docs`
- **ReDoc**: `http://localhost:8000/redoc`

---

## 🧪 Running Tests

The test suite consists of **240 automated tests** covering unit logic, DOCX/PDF extraction, thread safety, edge cases, input validation, backward compatibility, and endpoint concurrency.

```bash
# Run the complete test suite
pytest tests/ -v

# Run with short tracebacks
pytest tests/ -v --tb=short

# Run a specific test suite
pytest tests/test_ats_scorer.py -v
pytest tests/test_api_endpoints.py -v
```

---

## 📡 API Documentation

All protected endpoints require the HTTP header:
```http
X-API-Key: <AI_SERVICE_API_KEY>
```

### 1. Health Check
`GET /health` (Public)

Returns service health and model load status.

**Response (200 OK):**
```json
{
  "status": "ok",
  "model_loaded": true,
  "environment": "development"
}
```

---

### 2. Parse Resume PDF
`POST /api/v1/parse/resume`

Extracts structured contact information, skills, experience, education, and projects from a PDF resume.

- **Request**: `multipart/form-data` with field `file` containing PDF binary data.
- **Constraints**: Size ≤ `MAX_UPLOAD_SIZE_MB` (default 10 MB); signature must be `%PDF`.

**Response (200 OK):**
```json
{
  "full_name": "Jane Doe",
  "email": "jane.doe@example.com",
  "phone": "+1-555-0199",
  "summary": "Full-stack engineer with 6 years experience building distributed backends.",
  "skills": ["AWS", "Docker", "Go", "Kubernetes", "PostgreSQL", "Python"],
  "experience": [
    {
      "title": "Senior Software Engineer",
      "company": "Acme Corp",
      "start_date": "Jan 2021",
      "end_date": "Present",
      "description": "Led migration of monolith to microservices on AWS."
    }
  ],
  "education": [
    {
      "degree": "B.S. Computer Science",
      "institution": "University of Washington",
      "year": "2018"
    }
  ],
  "projects": [
    {
      "name": "ResumeIQ Platform",
      "description": "AI-powered career intelligence microservice.",
      "technologies": ["FastAPI", "Python", "Docker"],
      "url": "https://github.com/janedoe/resumeiq"
    }
  ],
  "raw_text": "Jane Doe\njane.doe@example.com..."
}
```

---

### 3. Parse Job Description
`POST /api/v1/parse/job`

Extracts classified requirements, required/preferred technical skills, certifications, and experience level.

**Request Body (JSON):**
```json
{
  "text": "Senior Python Engineer needed. Requirements: Python, Django, Docker, AWS. Preferred: Kubernetes, Redis. 5+ years experience. Full-time, Remote."
}
```

**Response (200 OK):**
```json
{
  "required_skills": ["AWS", "Django", "Docker", "Python"],
  "preferred_skills": ["Kubernetes", "Redis"],
  "certifications": [],
  "experience_level": "Senior",
  "experience_years": 5,
  "employment_type": "Full-time"
}
```

---

### 4. Text Embeddings
`POST /api/v1/embed/`

Generates dense 384-dimensional sentence embeddings using `all-MiniLM-L6-v2`.

**Request Body (JSON):**
```json
{
  "text": "Senior backend developer experienced with distributed databases."
}
```

**Response (200 OK):**
```json
{
  "embedding": [-0.0421, 0.0812, 0.0156, ...],
  "dimension": 384
}
```

---

### 5. Resume Analysis (Pre-Parsed JSON — Backward-Compatible)
`POST /api/v1/analyze/`

Orchestrates ATS scoring, semantic similarity matching, and skill gap identification in parallel across threads for callers providing already-extracted text and skill lists.

**Request Body (JSON):**
```json
{
  "resume_text": "Experienced software engineer specializing in Python, Docker, and AWS.",
  "job_text": "Seeking a Python Engineer with strong AWS and Kubernetes expertise.",
  "resume_skills": ["AWS", "Docker", "Python"],
  "job_required_skills": ["AWS", "Kubernetes", "Python"]
}
```

**Response (200 OK):**
```json
{
  "overall_score": 78,
  "ats_score": {
    "total": 75,
    "keyword_match": 80,
    "format_score": 60,
    "section_score": 83
  },
  "semantic_score": 82.5,
  "skill_gap": {
    "matching": ["AWS", "Python"],
    "missing": ["Kubernetes"],
    "additional": ["Docker"],
    "match_rate": 0.67
  },
  "recommendations": []
}
```

---

### 6. Integrated End-to-End Analysis (`POST /api/v1/analyze/full`)

Accepts a **PDF or DOCX resume file** together with a **job description** in a single multipart request, running the complete workflow:

```text
Upload (PDF/DOCX + JD)
  │
  ├─► UploadSizeLimitMiddleware (streaming HTTP 413 check)
  ├─► validate_file_bytes (magic-byte check: %PDF or OOXML DOCX -> HTTP 415)
  ├─► DocumentExtractor (PdfExtractor / DocxExtractor in ThreadPoolExecutor -> HTTP 422 if empty)
  ├─► Concurrent Parsing: ResumeParser.parse + JobParser.parse
  ├─► Concurrent Scoring: AtsScorer.score + SemanticMatcher.similarity + SkillGapAnalyzer (required & preferred)
  └─► RecommendationEngine.generate -> FullAnalysisResponse JSON
```

**Request (`multipart/form-data`):**
- `file` *(required)*: Binary `.pdf` or `.docx` file (`<= MAX_UPLOAD_SIZE_MB`)
- `job_description` *(required)*: Plain-text job description (`>= 50` non-whitespace chars)
- `job_title` *(optional)*: Explicit job title override

**Response (200 OK):**
```json
{
  "overall_score": 68,
  "ats_score": {
    "total": 61,
    "keyword_match": 56,
    "format_score": 60,
    "section_score": 83
  },
  "semantic_score": 84.0,
  "skill_gap": {
    "matching": ["AWS", "Docker", "FastAPI", "Microservices", "PostgreSQL", "Python"],
    "missing": ["API", "CI/CD", "REST", "REST API"],
    "additional": ["Git", "GitHub", "Go", "Kafka", "Kubernetes", "Redis", "pgvector"],
    "match_rate": 0.6
  },
  "preferred_skills": {
    "preferred_skills": ["Go", "Kafka", "Kubernetes", "Terraform"],
    "matching": ["Go", "Kafka", "Kubernetes"],
    "missing": ["Terraform"]
  },
  "resume": {
    "full_name": "Alex Mercer",
    "email": "alex.mercer@example.com",
    "phone": "+1 (415) 890-1234",
    "summary": "Senior Backend Engineer with 6+ years of experience building distributed APIs and ML data pipelines using Python, Go, FastAPI, and PostgreSQL.",
    "skills": ["AWS", "Docker", "FastAPI", "Git", "GitHub", "Go", "Kafka", "Kubernetes", "Microservices", "PostgreSQL", "Python", "Redis", "pgvector"],
    "experience": [
      {
        "title": "Senior Software Engineer",
        "company": "CloudScale Inc",
        "start_date": "Mar 2021",
        "end_date": "Present",
        "description": "- Architected microservices in Python, FastAPI, and Go handling 50k RPS\n- Managed PostgreSQL with pgvector and Redis clusters on AWS EKS"
      }
    ],
    "education": [
      {
        "degree": "B.S",
        "institution": "University of California, Berkeley",
        "year": "2018"
      }
    ],
    "projects": [
      {
        "name": "ResumeIQ Engine",
        "description": "Open-source resume intelligence tool using FastAPI and Docker\nhttps://github.com/amercer/resumeiq",
        "technologies": ["Docker", "FastAPI", "GitHub"],
        "url": "https://github.com/amercer/resumeiq"
      }
    ],
    "certifications": ["AWS Certified Solutions Architect"],
    "raw_text": "..."
  },
  "job": {
    "job_title": "Senior Backend Engineer",
    "required_skills": ["API", "AWS", "CI/CD", "Docker", "FastAPI", "Microservices", "PostgreSQL", "Python", "REST", "REST API"],
    "preferred_skills": ["Go", "Kafka", "Kubernetes", "Terraform"],
    "certifications": ["AWS Certified Solutions Architect", "CKA"],
    "experience_level": "Senior",
    "experience_years": 5,
    "education_requirements": ["Bachelor's degree in Computer Science"],
    "employment_type": "Full-time"
  },
  "recommendations": [
    "Address missing required skills by highlighting verified project or work experience with: API, CI/CD, REST, REST API.",
    "Consider showcasing familiarity or coursework in preferred skills to stand out: Terraform.",
    "Keyword match is 56%. Align resume wording with exact technical and domain terms from the job description.",
    "Note that the job mentions certifications (CKA). Include any equivalent credentials you currently hold."
  ]
}
```

---

## 📊 AI Scoring Methodology

All scores are deterministically normalized to `0–100`:

1. **Overall Compatibility Score (`overall_score`)**:
   - `round(0.50 × ats_score.total + 0.30 × semantic_score + 0.20 × skill_gap.match_rate × 100)`
2. **ATS Score (`ats_score.total`)**:
   - **Keyword Match (40%)**: Set overlap of non-stopword tokens (`\b\w{3,}\b`) between resume and JD.
   - **Section Completeness (25%)**: Coverage of 6 standard section headers (`experience`, `education`, `skills`, `summary`, `objective`, `projects`).
   - **Formatting Compliance (20%)**: `0` baseline; awards up to `60` pts for structured bullet lines and up to `40` pts for document line depth.
   - **Length / Readability (15%)**: Optimal `100` in `[300, 900]` words; linearly scaled outside that band.
3. **Semantic Similarity (`semantic_score`)**:
   - Cosine similarity between 384-D `all-MiniLM-L6-v2` embeddings of the full resume text and job description, scaled to `0.0–100.0`.
4. **Skill Gap Match Rate (`skill_gap.match_rate`)**:
   - `matched_required_skills / total_required_skills` (`0.0` when `job_required_skills` is empty). Case-insensitive comparison preserving canonical/job casing.

---

## 🔒 Security & Validation

- **Error Sanitization**: Unhandled exceptions return generic HTTP 500 error envelopes (`{"type": "internal_error", "detail": "An unexpected error occurred. Please try again later."}`). Tracebacks and internal filenames are strictly confined to server-side logs.
- **Payload Size Defense**: Oversized files are blocked at the streaming ASGI layer with HTTP 413.
- **Signature Verification**: Files without valid `%PDF` (on `/parse/resume`) or `%PDF` / OOXML `DOCX` (on `/analyze/full`) signatures are rejected with HTTP 415.
- **CORS Protection**: Access is restricted to configured frontend/backend origins (`ALLOWED_ORIGINS`).

---

## ⚠️ Known Limitations

1. **Scanned / Image PDFs**: The service extracts text using native PDF text operators (`pdfplumber` / `PyPDF2`). Image-only scanned resumes without an embedded text layer will return HTTP 422 ("Could not extract text from PDF"). OCR integration (e.g. Tesseract) is planned for future releases.
2. **Short Technical Terms in ATS Keyword Overlap**: The raw ATS keyword matching algorithm filters tokens under 3 characters to exclude common noise words. Short technical terms (such as `C`, `R`, `Go`) are accurately captured by the Skills Extractor and Semantic Matcher, while the keyword frequency count focuses on tokens with length ≥ 3.
3. **Regex-Based Section Detection**: Parsing relies on deterministic regex heuristics. Resumes with highly atypical multi-column or graphics-heavy layouts may yield partial section extraction; however, candidate information is never fabricated or guessed.
