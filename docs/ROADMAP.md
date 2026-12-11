# 🗺️ ResumeIQ – Development Roadmap

> **AI Career Intelligence Platform** — Phased development plan from foundation to production.
>
> **Team Size**: Solo developer or small team (2–3 devs)
> **Estimated Duration**: 13 weeks (MVP), ongoing post-MVP
> **Last Updated**: November 2026

---

## Table of Contents

- [Timeline Overview](#timeline-overview)
- [Dependency Graph](#dependency-graph)
- [Phase 0: Foundation & Setup](#phase-0-foundation--setup-week-1)
- [Phase 1: Authentication & Core Backend](#phase-1-authentication--core-backend-weeks-2-3)
- [Phase 2: Resume Management](#phase-2-resume-management-weeks-3-4)
- [Phase 3: Job Description Management](#phase-3-job-description-management-week-5)
- [Phase 4: AI Analysis Engine](#phase-4-ai-analysis-engine-weeks-6-8)
- [Phase 5: Career Recommendations](#phase-5-career-recommendations-weeks-9-10)
- [Phase 6: Dashboard & Analytics](#phase-6-dashboard--analytics-week-11)
- [Phase 7: Polish & Production Readiness](#phase-7-polish--production-readiness-weeks-12-13)
- [Future Enhancements (Post-MVP)](#future-enhancements-post-mvp)
- [Getting Started](#getting-started)

---

## Timeline Overview

```mermaid
gantt
    title ResumeIQ Development Roadmap
    dateFormat  YYYY-MM-DD
    axisFormat  Week %W

    section Foundation
    Phase 0 - Foundation & Setup           :done, p0, 2026-11-02, 7d

    section Core Backend
    Phase 1 - Auth & Core Backend          :p1, after p0, 14d

    section Data Management
    Phase 2 - Resume Management            :p2, after p1, 14d
    Phase 3 - Job Description Management   :p3, after p2, 7d

    section AI & Intelligence
    Phase 4 - AI Analysis Engine           :crit, p4, after p3, 21d
    Phase 5 - Career Recommendations       :p5, after p4, 14d

    section Finalization
    Phase 6 - Dashboard & Analytics        :p6, after p5, 7d
    Phase 7 - Polish & Production          :p7, after p6, 14d

    section Milestones
    MVP Complete                           :milestone, after p7, 0d
```

---

## Dependency Graph

```mermaid
flowchart TD
    P0["Phase 0\nFoundation & Setup"]
    P1["Phase 1\nAuth & Core Backend"]
    P2["Phase 2\nResume Management"]
    P3["Phase 3\nJob Descriptions"]
    P4["Phase 4\nAI Analysis Engine"]
    P5["Phase 5\nCareer Recommendations"]
    P6["Phase 6\nDashboard & Analytics"]
    P7["Phase 7\nPolish & Production"]

    P0 --> P1
    P1 --> P2
    P1 --> P3
    P2 --> P4
    P3 --> P4
    P4 --> P5
    P4 --> P6
    P5 --> P6
    P6 --> P7

    style P0 fill:#22c55e,stroke:#16a34a,color:#fff
    style P4 fill:#ef4444,stroke:#dc2626,color:#fff
    style P7 fill:#3b82f6,stroke:#2563eb,color:#fff
```

> [!NOTE]
> **Phases 2 and 3** can be developed in parallel if 2+ developers are available. **Phase 4** is the critical path — it has the longest duration and blocks both Phases 5 and 6.

---

## Phase 0: Foundation & Setup (Week 1) ✅

**Status**: Complete
**Goal**: Project scaffolding, development environment, and architecture documentation.

### Task Breakdown

| # | Task | Est. | Owner |
|---|------|------|-------|
| 0.1 | Initialize monorepo with Git, `.gitignore`, `README.md` | 1h | Fullstack |
| 0.2 | Create architecture documentation (`docs/ARCHITECTURE.md`) | 4h | Architect |
| 0.3 | Scaffold Spring Boot backend (`backend/`) with Maven | 2h | Backend |
| 0.4 | Scaffold FastAPI AI service (`ai-service/`) with Poetry/pip | 2h | AI/Backend |
| 0.5 | Scaffold React frontend (`frontend/`) with Vite + TypeScript + Tailwind | 2h | Frontend |
| 0.6 | Docker Compose for PostgreSQL 16 + pgvector | 2h | DevOps |
| 0.7 | Flyway migration baseline (users table, extensions) | 3h | Backend |
| 0.8 | GitHub Actions CI skeleton (lint, build, test) | 3h | DevOps |
| 0.9 | Environment variable management (`.env.example`, profiles) | 1h | Fullstack |
| 0.10 | Verify all services start and interconnect | 2h | Fullstack |

### Key Technical Considerations

- **pgvector extension**: Must be enabled in PostgreSQL via `CREATE EXTENSION IF NOT EXISTS vector;` in the initial Flyway migration (`V1__init.sql`).
- **Docker networking**: All services must resolve each other by service name within Docker Compose (`backend`, `ai-service`, `db`).
- **Profile management**: Spring Boot must support `dev`, `test`, and `prod` profiles. FastAPI uses `.env` files via `pydantic-settings`.
- **Monorepo structure**: Each service is self-contained with its own dependency management but shares a common Docker Compose orchestration.

### Testing Requirements

- All three services start without errors.
- Backend connects to PostgreSQL and runs Flyway migrations.
- AI service health endpoint (`/health`) returns `200 OK`.
- Frontend dev server compiles and loads in the browser.
- CI pipeline triggers on push and completes green.

### Definition of Done

- [x] Repository initialized with standard structure
- [x] Architecture documentation written and reviewed
- [x] All services scaffold and start locally
- [x] Docker Compose brings up full stack in one command
- [x] Flyway runs initial migration successfully
- [x] CI pipeline runs lint + build on push
- [x] `README.md` has Quick Start instructions

### Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| pgvector Docker image compatibility issues | Medium | Pin to `pgvector/pgvector:pg16` and test on CI |
| Python dependency conflicts | Low | Use virtual environments; pin all versions in `requirements.txt` |
| Port conflicts on developer machines | Low | Document required ports; make them configurable via `.env` |

---

## Phase 1: Authentication & Core Backend (Weeks 2–3)

**Status**: Not Started
**Goal**: Secure user authentication with JWT, user profiles, and core API infrastructure.
**Depends on**: Phase 0

### Task Breakdown

| # | Task | Est. | Owner |
|---|------|------|-------|
| 1.1 | Design `users` table schema (Flyway migration `V2__auth.sql`) | 2h | Backend |
| 1.2 | Implement `User` JPA entity and `UserRepository` | 2h | Backend |
| 1.3 | Implement `AuthService` — registration with BCrypt password hashing | 4h | Backend |
| 1.4 | Implement JWT utility class (access + refresh tokens, signing, validation) | 4h | Backend |
| 1.5 | Implement `JwtAuthenticationFilter` (OncePerRequestFilter) | 3h | Backend |
| 1.6 | Configure `SecurityFilterChain` (permit `/api/auth/**`, secure rest) | 3h | Backend |
| 1.7 | `AuthController` — `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/refresh` | 4h | Backend |
| 1.8 | `UserController` — `GET /api/users/me`, `PUT /api/users/me` | 3h | Backend |
| 1.9 | Global exception handler (`@RestControllerAdvice`) with standard error responses | 3h | Backend |
| 1.10 | Request validation with `jakarta.validation` annotations and `@Valid` | 2h | Backend |
| 1.11 | SpringDoc/Swagger integration (`/swagger-ui.html`) | 2h | Backend |
| 1.12 | Unit tests for `AuthService`, `JwtUtil`, `AuthController` | 6h | Backend |
| 1.13 | Integration tests with `@SpringBootTest` and Testcontainers | 4h | Backend |
| 1.14 | Frontend: Login and registration pages (basic forms) | 4h | Frontend |
| 1.15 | Frontend: Axios interceptor for JWT attach and refresh | 3h | Frontend |
| 1.16 | Frontend: Auth context / Zustand store for user state | 3h | Frontend |
| 1.17 | Frontend: Protected route wrapper component | 2h | Frontend |

### Key Technical Considerations

- **JWT Structure**: Access token (15 min expiry) contains `userId`, `email`, `roles`. Refresh token (7 days) is stored in an HTTP-only cookie or secure local storage.
- **Password Policy**: Minimum 8 characters, enforced via `@Size` and custom validator. Hash with `BCryptPasswordEncoder` (strength 12).
- **Refresh Flow**: On 401, the Axios interceptor calls `/api/auth/refresh` with the refresh token. If that also fails, redirect to login.
- **CORS**: Configure `CorsConfigurationSource` to allow frontend origin (`http://localhost:5173`) with credentials.
- **Error Response Format**: Standardize on `{ timestamp, status, error, message, path, validationErrors? }` across all endpoints.

```java
// Standard error response structure
public record ApiError(
    LocalDateTime timestamp,
    int status,
    String error,
    String message,
    String path,
    Map<String, String> validationErrors
) {}
```

### Testing Requirements

- **Unit**: `JwtUtil` token generation/validation, `AuthService` register/login logic, password hashing.
- **Integration**: Full auth flow — register → login → access protected route → refresh token → access again.
- **Security**: Verify unauthenticated requests to protected endpoints return `401`. Verify expired tokens return `401`. Verify invalid tokens return `401`.
- **Validation**: Registration with missing/invalid fields returns `400` with field-level errors.

### Definition of Done

- [ ] Users can register with email/password
- [ ] Users can login and receive JWT access + refresh tokens
- [ ] Protected endpoints reject unauthenticated requests
- [ ] Token refresh flow works end-to-end
- [ ] User can view and update their profile
- [ ] Swagger UI is accessible and documents all endpoints
- [ ] All auth tests pass (unit + integration)
- [ ] Frontend login/register forms work against the API
- [ ] Frontend protected routes redirect unauthenticated users

### Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| JWT secret key management in production | High | Use env variable `JWT_SECRET`; rotate periodically; never commit |
| Refresh token theft | High | Use HTTP-only cookies; implement token revocation on logout |
| CORS misconfiguration blocking frontend | Medium | Test CORS early; use wildcard only in dev profile |
| Spring Security filter chain ordering bugs | Medium | Write integration tests first; debug with `logging.level.org.springframework.security=DEBUG` |

---

## Phase 2: Resume Management (Weeks 3–4)

**Status**: Not Started
**Goal**: Complete resume upload, parsing, and management pipeline with AI-powered text extraction.
**Depends on**: Phase 1

### Task Breakdown

| # | Task | Est. | Owner |
|---|------|------|-------|
| 2.1 | Design `resumes` table schema (Flyway migration `V3__resumes.sql`) — includes `parsed_data JSONB` | 2h | Backend |
| 2.2 | `Resume` JPA entity with `@Type(JsonBinaryType.class)` for JSONB | 3h | Backend |
| 2.3 | `ResumeRepository` with custom queries (filter by user, status, date range) | 2h | Backend |
| 2.4 | `ResumeService` — upload, CRUD, pagination | 4h | Backend |
| 2.5 | `ResumeController` — `POST /api/resumes/upload`, `GET /api/resumes`, `GET /api/resumes/{id}`, `DELETE /api/resumes/{id}` | 4h | Backend |
| 2.6 | File upload with multipart handling, size limit (10 MB), type validation (PDF) | 3h | Backend |
| 2.7 | File storage strategy (local filesystem in dev, S3-compatible in prod) | 3h | Backend |
| 2.8 | AI Service: PDF text extraction endpoint (`POST /api/parse-resume`) using `PyPDF2`/`pdfplumber` | 4h | AI/Backend |
| 2.9 | AI Service: Resume section detection (experience, education, skills, summary) | 6h | AI/Backend |
| 2.10 | AI Service: Skills extraction from resume text using NLP | 4h | AI/Backend |
| 2.11 | Backend → AI Service integration via `RestTemplate`/`WebClient` for parsing | 3h | Backend |
| 2.12 | Async processing: Parse resume in background, update status (UPLOADED → PARSING → PARSED → FAILED) | 4h | Backend |
| 2.13 | Unit tests for `ResumeService`, parsing integration | 4h | Backend |
| 2.14 | AI Service: Unit tests for PDF extraction and section detection | 4h | AI/Backend |
| 2.15 | Frontend: Resume upload page with drag-and-drop (`react-dropzone`) | 4h | Frontend |
| 2.16 | Frontend: Upload progress indicator | 2h | Frontend |
| 2.17 | Frontend: Resume list view with pagination, search, and status badges | 4h | Frontend |
| 2.18 | Frontend: Resume detail view showing parsed sections | 4h | Frontend |

### Key Technical Considerations

- **JSONB Parsed Data**: Store extracted resume data as a flexible JSON structure to accommodate varying resume formats:
  ```json
  {
    "fullName": "John Doe",
    "email": "john@example.com",
    "phone": "+1-555-0100",
    "summary": "Senior software engineer with...",
    "skills": ["Java", "Spring Boot", "Python", "Docker"],
    "experience": [
      {
        "title": "Senior Engineer",
        "company": "TechCorp",
        "startDate": "2022-01",
        "endDate": "present",
        "description": "Led backend team..."
      }
    ],
    "education": [
      {
        "degree": "B.S. Computer Science",
        "institution": "MIT",
        "year": "2018"
      }
    ]
  }
  ```
- **File Storage**: Use `MultipartFile` with configurable max size via `spring.servlet.multipart.max-file-size=10MB`. Store files on disk (configurable path) with UUID-based filenames to prevent collisions.
- **Async Processing**: Use `@Async` with a `TaskExecutor` for resume parsing. Frontend polls status via `GET /api/resumes/{id}` or (future) SSE/WebSocket.
- **PDF Extraction**: Use `pdfplumber` for accurate text extraction with layout preservation. Fall back to `PyPDF2` for simple text-only PDFs.

### Testing Requirements

- **Unit**: File validation (type, size), CRUD operations, status transitions.
- **Integration**: Upload PDF → trigger parse → verify parsed data stored in DB.
- **AI Service**: Parse known PDF fixtures and assert extracted sections match expected output.
- **Frontend**: Upload flow, error states (wrong file type, too large), list pagination.

### Definition of Done

- [ ] Users can upload PDF resumes (max 10 MB)
- [ ] Uploaded resumes are automatically sent to AI service for parsing
- [ ] Parsed data (name, skills, experience, education) is stored as JSONB
- [ ] Resume status lifecycle works (UPLOADED → PARSING → PARSED / FAILED)
- [ ] Users can list, view details, and delete their resumes
- [ ] Pagination and filtering work on resume list
- [ ] Frontend shows drag-and-drop upload with progress
- [ ] Frontend displays parsed resume sections in a readable layout
- [ ] All tests pass

### Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Poor PDF text extraction quality | High | Test with diverse resume formats; allow manual corrections; consider OCR fallback |
| Large file uploads causing memory issues | Medium | Stream uploads; enforce size limits; use disk-backed temp files |
| AI service timeout during parsing | Medium | Set reasonable timeouts (30s); implement retry with backoff; async status polling |
| Resume section detection inaccuracy | Medium | Start with heuristic patterns; iterate with user feedback; log failures for analysis |

---

## Phase 3: Job Description Management (Week 5)

**Status**: Not Started
**Goal**: Full CRUD for job descriptions with text parsing and skill extraction.
**Depends on**: Phase 1 (Phase 2 can run in parallel)

### Task Breakdown

| # | Task | Est. | Owner |
|---|------|------|-------|
| 3.1 | Design `job_descriptions` table (Flyway migration `V4__jobs.sql`) — includes `extracted_skills JSONB` | 2h | Backend |
| 3.2 | `JobDescription` JPA entity | 2h | Backend |
| 3.3 | `JobDescriptionRepository` with filtering (company, title, date) | 2h | Backend |
| 3.4 | `JobDescriptionService` — CRUD with validation | 3h | Backend |
| 3.5 | `JobDescriptionController` — full REST endpoints under `/api/jobs` | 3h | Backend |
| 3.6 | AI Service: Job description parsing endpoint (`POST /api/parse-job`) | 3h | AI/Backend |
| 3.7 | AI Service: Required skills extraction (technical, soft, certifications) | 4h | AI/Backend |
| 3.8 | AI Service: Experience level and requirements extraction | 3h | AI/Backend |
| 3.9 | Backend → AI Service integration for job parsing | 2h | Backend |
| 3.10 | Unit and integration tests | 4h | Backend |
| 3.11 | Frontend: Job description create/edit form (rich text area) | 3h | Frontend |
| 3.12 | Frontend: Job description list with search and filters | 3h | Frontend |
| 3.13 | Frontend: Job detail view showing extracted requirements | 2h | Frontend |

### Key Technical Considerations

- **Extracted Skills Schema**: Categorize skills into `{ required: [...], preferred: [...], certifications: [...] }` for granular matching in Phase 4.
- **Text Parsing**: Job descriptions are entered as plain text or pasted from job boards. NLP is used to extract structured requirements — not just keywords, but contextual understanding of "nice to have" vs. "must have."
- **Deduplication**: Normalize skill names (e.g., "JS" → "JavaScript", "k8s" → "Kubernetes") using a skills taxonomy mapping.

### Testing Requirements

- **Unit**: CRUD operations, input validation, skill extraction logic.
- **Integration**: Create JD → parse → verify extracted skills in DB.
- **AI Service**: Parse sample job descriptions and assert skills extraction accuracy.

### Definition of Done

- [ ] Users can create, read, update, and delete job descriptions
- [ ] Job descriptions are automatically parsed for skills and requirements
- [ ] Extracted data includes required skills, preferred skills, experience level
- [ ] List view supports pagination, search by title/company
- [ ] Frontend form validates required fields and handles errors
- [ ] All tests pass

### Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Job description formats vary wildly | Medium | Focus on common patterns; allow manual skill tagging as fallback |
| Skills taxonomy maintenance overhead | Low | Start with a static mapping; plan for community-contributed updates |
| NLP model accuracy on niche job descriptions | Medium | Log extraction results; allow user corrections; retrain with feedback |

---

## Phase 4: AI Analysis Engine (Weeks 6–8) 🔴 Critical Path

**Status**: Not Started
**Goal**: Core analysis pipeline — ATS scoring, semantic matching with sentence transformers, skill gap analysis, and embedding-based comparison.
**Depends on**: Phase 2 + Phase 3

> [!IMPORTANT]
> This is the **most complex and critical phase**. It implements the core value proposition of ResumeIQ. Allocate extra time for testing and iteration. Consider breaking into sub-sprints.

### Task Breakdown

| # | Task | Est. | Owner |
|---|------|------|-------|
| **ATS Scoring** | | | |
| 4.1 | Design ATS scoring algorithm (keyword match, format analysis, section completeness) | 6h | AI/Backend |
| 4.2 | Implement keyword frequency matching (TF-IDF based) | 4h | AI/Backend |
| 4.3 | Implement format analysis (section headers, bullet points, length) | 4h | AI/Backend |
| 4.4 | Implement section completeness scoring (contact, summary, experience, education, skills) | 3h | AI/Backend |
| 4.5 | Composite ATS score aggregation with configurable weights | 3h | AI/Backend |
| **Semantic Matching** | | | |
| 4.6 | Select and integrate Sentence Transformer model (`all-MiniLM-L6-v2`) | 4h | AI/Backend |
| 4.7 | Implement embedding generation for resume text | 4h | AI/Backend |
| 4.8 | Implement embedding generation for job description text | 2h | AI/Backend |
| 4.9 | Store embeddings in pgvector (`vector(384)` column) | 3h | Backend |
| 4.10 | Implement cosine similarity calculation for resume ↔ job matching | 3h | AI/Backend |
| **Skill Gap Analysis** | | | |
| 4.11 | Compare extracted resume skills vs. job required skills | 4h | AI/Backend |
| 4.12 | Categorize gaps: missing critical, missing preferred, matching | 3h | AI/Backend |
| 4.13 | Generate skill gap report with improvement suggestions | 4h | AI/Backend |
| **Analysis Pipeline** | | | |
| 4.14 | Design `analyses` table (Flyway migration `V5__analyses.sql`) | 2h | Backend |
| 4.15 | `Analysis` entity with relationships to Resume and JobDescription | 3h | Backend |
| 4.16 | `AnalysisService` — orchestrate analysis pipeline (ATS + semantic + skill gap) | 6h | Backend |
| 4.17 | `AnalysisController` — `POST /api/analyses`, `GET /api/analyses/{id}`, `GET /api/analyses` | 4h | Backend |
| 4.18 | Backend → AI Service integration for analysis endpoints | 4h | Backend |
| 4.19 | Async analysis execution with status tracking | 3h | Backend |
| **Frontend** | | | |
| 4.20 | Analysis trigger page (select resume + job description → analyze) | 4h | Frontend |
| 4.21 | Analysis results page with tabbed sections (ATS, Semantic, Skills) | 6h | Frontend |
| 4.22 | Score visualization — circular progress, bar charts (Recharts) | 6h | Frontend |
| 4.23 | Skill gap visualization — matching/missing skills with color coding | 4h | Frontend |
| **Testing** | | | |
| 4.24 | Unit tests for scoring algorithms | 6h | AI/Backend |
| 4.25 | Integration tests for full analysis pipeline | 6h | Backend |
| 4.26 | Frontend component tests for visualizations | 3h | Frontend |

### Key Technical Considerations

- **Sentence Transformers Model**: Use `all-MiniLM-L6-v2` (22M params, 384-dim embeddings) for the best speed/quality balance. Load the model at AI service startup and cache it.
  ```python
  from sentence_transformers import SentenceTransformer
  model = SentenceTransformer('all-MiniLM-L6-v2')
  embeddings = model.encode(["resume text", "job description"])
  ```
- **pgvector Storage**: Add a `vector(384)` column to the resumes/jobs tables. Use `<=>` operator for cosine distance queries.
  ```sql
  ALTER TABLE resumes ADD COLUMN embedding vector(384);
  -- Find most similar job descriptions
  SELECT id, 1 - (embedding <=> :query_embedding) AS similarity
  FROM job_descriptions ORDER BY embedding <=> :query_embedding LIMIT 5;
  ```
- **ATS Scoring Weights** (configurable):
  - Keyword match: 40%
  - Section completeness: 25%
  - Format compliance: 20%
  - Length and readability: 15%
- **Analysis Result Schema**:
  ```json
  {
    "overallScore": 78,
    "atsScore": { "total": 72, "keywordMatch": 68, "formatScore": 85, "sectionScore": 70 },
    "semanticScore": 82,
    "skillGap": {
      "matching": ["Java", "Spring Boot", "REST APIs"],
      "missing": ["Kubernetes", "AWS"],
      "additional": ["Python", "FastAPI"]
    },
    "recommendations": ["Add Kubernetes experience", "Highlight cloud deployment work"]
  }
  ```

### Testing Requirements

- **Unit**: Each scoring component (keyword match, format, sections) tested independently with known inputs/outputs.
- **Integration**: Full pipeline — upload resume + create JD → trigger analysis → verify all scores computed and stored.
- **Accuracy**: Test against 5–10 sample resume/JD pairs with manually verified expected scores (within ±10% tolerance).
- **Performance**: Embedding generation should complete within 5 seconds. Full analysis within 30 seconds.
- **Frontend**: Visualizations render correctly for edge cases (0%, 100%, missing data).

### Definition of Done

- [ ] ATS score calculated with keyword, format, and section sub-scores
- [ ] Sentence transformer generates embeddings stored in pgvector
- [ ] Semantic similarity score computed between resume and job description
- [ ] Skill gap analysis identifies matching, missing, and extra skills
- [ ] Full analysis pipeline runs async with status tracking
- [ ] Results stored in database and retrievable via API
- [ ] Frontend displays all scores with charts and visualizations
- [ ] Skill gap shown with clear matching/missing breakdown
- [ ] Analysis can be triggered for any resume + job description combination
- [ ] All tests pass with acceptable accuracy on sample data

### Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Sentence transformer model size (~90MB) | Medium | Download on first startup; cache in Docker volume; use quantized model |
| Embedding generation slow on CPU | High | Use batching; consider GPU inference for prod; cache embeddings |
| ATS scoring algorithm accuracy questioned by users | High | Make weights configurable; show sub-score breakdown for transparency |
| pgvector query performance at scale | Medium | Create HNSW index: `CREATE INDEX ON resumes USING hnsw (embedding vector_cosine_ops)` |
| Analysis pipeline timeout | Medium | Use async processing; implement circuit breaker between backend and AI service |

---

## Phase 5: Career Recommendations (Weeks 9–10)

**Status**: Not Started
**Goal**: AI-powered career recommendations using Google Gemini based on analysis results.
**Depends on**: Phase 4

### Task Breakdown

| # | Task | Est. | Owner |
|---|------|------|-------|
| 5.1 | Set up Gemini API credentials and client configuration | 2h | AI/Backend |
| 5.2 | Design prompt engineering templates for each recommendation type | 6h | AI/Backend |
| 5.3 | Implement recommendation generation service in AI microservice | 6h | AI/Backend |
| 5.4 | Recommendation type: **Skill Improvement** — learn paths, resources, priorities | 4h | AI/Backend |
| 5.5 | Recommendation type: **Resume Optimization** — wording, formatting, content suggestions | 4h | AI/Backend |
| 5.6 | Recommendation type: **Role Suggestions** — alternative roles that match the profile | 4h | AI/Backend |
| 5.7 | Recommendation type: **Career Path** — short/medium/long-term career planning | 4h | AI/Backend |
| 5.8 | Design `recommendations` table (Flyway migration `V6__recommendations.sql`) | 2h | Backend |
| 5.9 | `Recommendation` entity and repository | 2h | Backend |
| 5.10 | `RecommendationService` — orchestrate generation, storage, retrieval | 4h | Backend |
| 5.11 | `RecommendationController` — `POST /api/recommendations/generate`, `GET /api/recommendations` | 3h | Backend |
| 5.12 | Rate limiting on Gemini API calls (per-user, per-day) | 3h | Backend |
| 5.13 | Recommendation caching (don't regenerate if inputs unchanged) | 3h | Backend |
| 5.14 | Unit and integration tests | 6h | Backend |
| 5.15 | Frontend: Recommendations page with categorized sections | 4h | Frontend |
| 5.16 | Frontend: Interactive recommendation cards (expand/collapse, save/dismiss) | 4h | Frontend |
| 5.17 | Frontend: Recommendation history timeline | 3h | Frontend |

### Key Technical Considerations

- **Gemini API Integration**: Use `google-generativeai` Python SDK. Configure with API key from environment variable.
  ```python
  import google.generativeai as genai
  genai.configure(api_key=os.environ["GEMINI_API_KEY"])
  model = genai.GenerativeModel("gemini-pro")
  ```
- **Prompt Engineering**: Construct prompts that include analysis context (scores, skill gaps, career history) for personalized recommendations. Use structured output (JSON mode) for parseable responses.
  ```
  System: You are a career advisor. Based on the following analysis...
  Context: ATS Score: 72%, Missing Skills: [Kubernetes, AWS], Experience: 5 years Java
  Task: Provide 3-5 specific, actionable skill improvement recommendations.
  Format: Return JSON array with { title, description, priority, estimatedTimeToLearn, resources[] }
  ```
- **Rate Limiting**: Implement per-user daily limits (e.g., 20 recommendation requests/day) to control API costs. Use `bucket4j` or a custom Redis-based counter.
- **Caching**: Hash the analysis inputs and cache recommendations. If the same resume + JD combination hasn't changed, return cached recommendations.

### Testing Requirements

- **Unit**: Prompt construction, response parsing, caching logic.
- **Integration**: Full flow — analysis result → generate recommendations → store → retrieve. Use mocked Gemini responses in CI.
- **Rate Limiting**: Verify limits are enforced and return `429 Too Many Requests`.
- **Frontend**: Card rendering, expand/collapse behavior, history display.

### Definition of Done

- [ ] Gemini API integration configured and working
- [ ] Four recommendation types generate successfully (skill, resume, role, career)
- [ ] Recommendations are personalized based on analysis results
- [ ] Recommendations stored in database with history
- [ ] Rate limiting prevents API abuse
- [ ] Caching avoids redundant API calls
- [ ] Frontend displays categorized recommendations with interactive cards
- [ ] Recommendation history is viewable
- [ ] All tests pass (with mocked Gemini API in CI)

### Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Gemini API costs escalating | High | Implement rate limiting; cache aggressively; monitor usage with alerts |
| Gemini API downtime or rate limits | Medium | Implement fallback to cached/template recommendations; circuit breaker pattern |
| Low-quality or hallucinated recommendations | High | Validate output structure; add disclaimer; allow user feedback (thumbs up/down) |
| API key exposure | Critical | Store in env vars only; never log; rotate periodically |
| Prompt injection via resume/JD content | Medium | Sanitize inputs; use system prompts; validate output format |

---

## Phase 6: Dashboard & Analytics (Week 11)

**Status**: Not Started
**Goal**: Comprehensive user dashboard with analytics, trends, and data visualizations.
**Depends on**: Phase 4 + Phase 5

### Task Breakdown

| # | Task | Est. | Owner |
|---|------|------|-------|
| 6.1 | `DashboardController` — `GET /api/dashboard/stats` aggregation endpoint | 4h | Backend |
| 6.2 | Dashboard data service — aggregate user's analyses, scores, recommendations | 4h | Backend |
| 6.3 | Analysis history endpoint with trend data (scores over time) | 3h | Backend |
| 6.4 | Resume comparison endpoint (compare 2 resumes against same JD) | 4h | Backend |
| 6.5 | Frontend: Dashboard layout with responsive grid | 4h | Frontend |
| 6.6 | Frontend: Overview stats cards (total resumes, analyses, avg score) with Framer Motion entrance animations | 3h | Frontend |
| 6.7 | Frontend: Score trend line chart (Recharts) | 4h | Frontend |
| 6.8 | Frontend: Skills radar chart (top skills across analyses) | 4h | Frontend |
| 6.9 | Frontend: Recent activity timeline | 3h | Frontend |
| 6.10 | Frontend: Resume comparison side-by-side view | 4h | Frontend |
| 6.11 | Frontend: Animated transitions between dashboard sections | 3h | Frontend |
| 6.12 | Performance optimization (memoization, lazy loading) | 3h | Frontend |
| 6.13 | Unit and integration tests | 4h | Fullstack |

### Key Technical Considerations

- **Aggregation Queries**: Use PostgreSQL aggregate functions and `GROUP BY` for efficient stats computation. Consider materialized views for frequently accessed dashboards.
- **Framer Motion**: Use `motion.div` with `initial`, `animate`, and `transition` for staggered card animations. Use `AnimatePresence` for route transitions.
  ```tsx
  <motion.div
    initial={{ opacity: 0, y: 20 }}
    animate={{ opacity: 1, y: 0 }}
    transition={{ delay: index * 0.1 }}
  >
    <StatCard title="ATS Score" value={avgScore} />
  </motion.div>
  ```
- **Recharts**: Use `ResponsiveContainer`, `LineChart`, `RadarChart` for data visualizations. Handle empty states gracefully.
- **Data Freshness**: Dashboard stats can be slightly stale. Cache with 5-minute TTL on the backend.

### Testing Requirements

- **Unit**: Aggregation service logic, correct stat calculations.
- **Integration**: Dashboard endpoint returns correct stats for a user with known analysis data.
- **Frontend**: Charts render with various data sets including edge cases (no data, single data point, many data points).
- **Visual**: Animations don't cause layout shifts; responsive design works on mobile.

### Definition of Done

- [ ] Dashboard shows overview stats (resumes count, analyses count, average score)
- [ ] Score trend chart displays improvement over time
- [ ] Skills radar/bar chart shows top skills across analyses
- [ ] Recent activity timeline shows latest actions
- [ ] Resume comparison view works side-by-side
- [ ] Framer Motion animations are smooth and performant
- [ ] Dashboard is responsive on tablet and mobile
- [ ] All tests pass

### Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Dashboard query performance with many analyses | Medium | Index key columns; cache aggregations; paginate history |
| Animation jank on low-end devices | Low | Use `will-change` hints; reduce animation complexity on mobile; respect `prefers-reduced-motion` |
| Chart library bundle size | Low | Tree-shake Recharts; lazy-load chart components |

---

## Phase 7: Polish & Production Readiness (Weeks 12–13)

**Status**: Not Started
**Goal**: Harden the application for production — error handling, performance, security, testing, and deployment.
**Depends on**: All previous phases

### Task Breakdown

| # | Task | Est. | Owner |
|---|------|------|-------|
| **Error Handling & UX** | | | |
| 7.1 | Audit and improve all error handling paths | 4h | Fullstack |
| 7.2 | Add loading skeleton screens for all data-fetching pages | 4h | Frontend |
| 7.3 | Add toast notifications for success/error actions | 2h | Frontend |
| 7.4 | Empty state illustrations and messaging | 2h | Frontend |
| 7.5 | Responsive design audit (mobile, tablet, desktop) | 4h | Frontend |
| **Performance** | | | |
| 7.6 | Backend: Add Redis caching for hot endpoints (dashboard, analysis results) | 4h | Backend |
| 7.7 | Backend: Query optimization with `EXPLAIN ANALYZE`, add missing indexes | 4h | Backend |
| 7.8 | Backend: Connection pooling tuning (HikariCP) | 2h | Backend |
| 7.9 | Frontend: Code splitting and lazy loading for routes | 3h | Frontend |
| 7.10 | Frontend: Image and asset optimization | 2h | Frontend |
| 7.11 | Frontend: Bundle size analysis and reduction | 2h | Frontend |
| **Security** | | | |
| 7.12 | OWASP Top 10 audit checklist | 6h | Backend |
| 7.13 | Input sanitization review (XSS, SQL injection) | 4h | Backend |
| 7.14 | Rate limiting on all public endpoints (bucket4j / Spring Cloud Gateway) | 4h | Backend |
| 7.15 | HTTPS configuration and security headers (CSP, HSTS) | 3h | DevOps |
| 7.16 | Dependency vulnerability scan (OWASP Dependency-Check, `npm audit`) | 2h | DevOps |
| **Testing** | | | |
| 7.17 | Increase backend unit test coverage to ≥ 80% | 8h | Backend |
| 7.18 | E2E tests with Playwright (critical paths: auth, upload, analyze) | 8h | Frontend |
| 7.19 | AI Service: pytest coverage for all endpoints | 4h | AI/Backend |
| 7.20 | Load testing with k6 or Locust (target: 100 concurrent users) | 4h | DevOps |
| **Deployment** | | | |
| 7.21 | Production Dockerfiles (multi-stage builds, non-root users) | 4h | DevOps |
| 7.22 | Production Docker Compose with resource limits, health checks, restart policies | 3h | DevOps |
| 7.23 | Environment-specific configuration (dev/staging/prod) | 2h | DevOps |
| 7.24 | GitHub Actions: Build, test, push Docker images | 4h | DevOps |
| 7.25 | Deployment documentation (cloud provider setup, env vars, DNS) | 4h | DevOps |
| 7.26 | Monitoring setup (health endpoints, structured logging) | 3h | DevOps |

### Key Technical Considerations

- **Production Dockerfiles**: Use multi-stage builds to minimize image size. Run as non-root user. Include health check instructions.
  ```dockerfile
  # Backend multi-stage
  FROM maven:3.9-eclipse-temurin-17 AS build
  WORKDIR /app
  COPY pom.xml .
  RUN mvn dependency:go-offline
  COPY src ./src
  RUN mvn package -DskipTests

  FROM eclipse-temurin:17-jre-jammy
  RUN addgroup --system app && adduser --system --ingroup app app
  USER app
  COPY --from=build /app/target/*.jar app.jar
  HEALTHCHECK CMD curl -f http://localhost:8080/actuator/health || exit 1
  ENTRYPOINT ["java", "-jar", "app.jar"]
  ```
- **Security Headers**: Configure via Spring Security:
  ```java
  http.headers(h -> h
      .contentSecurityPolicy(csp -> csp.policyDirectives("default-src 'self'"))
      .httpStrictTransportSecurity(hsts -> hsts.maxAgeInSeconds(31536000))
      .frameOptions(HeadersConfigurer.FrameOptionsConfig::deny)
  );
  ```
- **Rate Limiting**: 100 requests/minute for authenticated users, 20 requests/minute for unauthenticated endpoints.
- **Structured Logging**: Use SLF4J + Logback with JSON format for production. Include correlation IDs across services.

### Testing Requirements

- **Coverage**: Backend ≥ 80%, AI Service ≥ 75%, Frontend ≥ 70% (critical components).
- **E2E**: Playwright tests for: registration → login → upload resume → create JD → trigger analysis → view results → view dashboard.
- **Load**: Application handles 100 concurrent users without degradation (response time < 2s for API, < 5s for analysis).
- **Security**: No critical or high vulnerabilities in dependency scans. OWASP Top 10 checklist completed.

### Definition of Done

- [ ] All error states handled gracefully with user-friendly messages
- [ ] Loading skeletons on all data-fetching pages
- [ ] Responsive design works on mobile (≥ 375px)
- [ ] Redis caching reduces dashboard load time by ≥ 50%
- [ ] All database queries optimized (no N+1, no full table scans)
- [ ] OWASP Top 10 audit completed with no critical findings
- [ ] Rate limiting active on all endpoints
- [ ] Security headers configured
- [ ] Test coverage meets targets
- [ ] E2E tests pass for critical flows
- [ ] Production Docker images build and run
- [ ] Deployment documentation is complete and verified
- [ ] Application handles 100 concurrent users

### Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Insufficient test coverage delays release | Medium | Prioritize testing for critical paths; use coverage tools to identify gaps |
| Production config differs from dev causing bugs | High | Test with production-like Docker Compose; use staging environment |
| Performance bottlenecks discovered late | Medium | Run load tests early (week 12); profile before optimizing |
| Security vulnerabilities in dependencies | High | Automate dependency scanning in CI; subscribe to security advisories |

---

## Future Enhancements (Post-MVP)

Prioritized backlog for continuous improvement after the MVP launch.

### High Priority (Next Quarter)

| Feature | Description | Complexity |
|---------|-------------|------------|
| 📄 Multiple Resume Versions | Compare different versions of the same resume | Medium |
| 🏭 Industry-Specific ATS Templates | Tailored scoring for tech, finance, healthcare, etc. | Medium |
| 📧 Email Notifications | Weekly digest of recommendations, score changes | Medium |
| 📥 Export Reports as PDF | Generate downloadable analysis reports | Medium |

### Medium Priority

| Feature | Description | Complexity |
|---------|-------------|------------|
| 🔗 LinkedIn Profile Import | Import profile data via LinkedIn API or PDF export | High |
| ✉️ Cover Letter Generation | AI-generated cover letters based on resume + JD match | Medium |
| 🎤 Interview Prep Questions | Generate likely interview questions based on skill gaps | Medium |
| 🌐 Browser Extension | Auto-extract JDs from job boards (LinkedIn, Indeed) | High |

### Lower Priority (Future)

| Feature | Description | Complexity |
|---------|-------------|------------|
| 📊 Real-Time Job Market Data | Integrate job market APIs for demand trends | High |
| 👥 Team/Organization Features | Multi-user workspaces, team analytics | High |
| 🌍 Multi-Language Support | i18n for UI, multilingual resume parsing | High |
| 📱 Mobile App | React Native or PWA | High |

---

## Getting Started

Follow these steps after cloning the repository to begin development.

### 1. Prerequisites

Ensure the following are installed:

| Tool | Version | Verify |
|------|---------|--------|
| Java JDK | 17+ | `java -version` |
| Maven | 3.9+ | `mvn -version` |
| Node.js | 18+ | `node -v` |
| npm | 9+ | `npm -v` |
| Python | 3.11+ | `python --version` |
| Docker & Docker Compose | Latest | `docker compose version` |
| Git | Latest | `git --version` |

### 2. Clone & Configure

```bash
# Clone the repository
git clone https://github.com/your-username/ResumeIQ.git
cd ResumeIQ

# Copy environment template
cp .env.example .env

# Edit .env with your configuration:
#   - POSTGRES_PASSWORD (generate a strong password)
#   - JWT_SECRET (generate with: openssl rand -base64 64)
#   - GEMINI_API_KEY (from https://makersuite.google.com/app/apikey)
```

### 3. Start Infrastructure

```bash
# Start PostgreSQL with pgvector
docker compose -f docker/docker-compose.yml up db -d

# Verify database is running
docker compose -f docker/docker-compose.yml logs db
```

### 4. Start Backend

```bash
cd backend

# Install dependencies and run
mvn clean install -DskipTests
mvn spring-boot:run -Dspring-boot.run.profiles=dev

# Verify: http://localhost:8080/actuator/health → {"status": "UP"}
# Swagger: http://localhost:8080/swagger-ui.html
```

### 5. Start AI Service

```bash
cd ai-service

# Create virtual environment
python -m venv venv
# Linux/macOS: source venv/bin/activate
# Windows: .\venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run the service
uvicorn app.main:app --reload --port 8000

# Verify: http://localhost:8000/health → {"status": "ok"}
# Docs:   http://localhost:8000/docs
```

### 6. Start Frontend

```bash
cd frontend

# Install dependencies
npm install

# Start dev server
npm run dev

# Verify: http://localhost:5173
```

### 7. Development Workflow

```bash
# Create a feature branch
git checkout -b feature/phase-1-auth

# Make changes, test, commit
mvn test                    # Backend tests
cd ai-service && pytest     # AI service tests
cd frontend && npm test     # Frontend tests

# Push and create a PR
git push origin feature/phase-1-auth
```

### 8. Recommended Development Order

> [!TIP]
> Follow the phase order in this roadmap. Within each phase, start with backend → AI service → frontend to ensure APIs are ready when the UI needs them.

1. **Backend first** — Define entities, repositories, services, controllers
2. **AI service second** — Implement the AI/ML endpoints the backend calls
3. **Frontend last** — Build the UI against the working API
4. **Tests throughout** — Write tests as you implement, not after

---

> [!NOTE]
> This roadmap is a living document. Update phase statuses, adjust estimates, and add learnings as development progresses. Review and revise at the end of each phase.

<p align="center"><strong>Built with ❤️ — Let's build something great.</strong></p>
