# 🏗️ ResumeIQ – Architecture Documentation

> **AI Career Intelligence Platform** — Technical architecture, design decisions, and service contracts.
>
> **Version**: 1.0 | **Last Updated**: November 2026

---

## Table of Contents

- [System Overview](#system-overview)
- [Architecture Style](#architecture-style)
- [Service Inventory](#service-inventory)
- [Architecture Diagram](#architecture-diagram)
- [Data Flow Diagrams](#data-flow-diagrams)
- [Database Schema](#database-schema)
- [API Contract](#api-contract)
- [Security Architecture](#security-architecture)
- [Key Technical Decisions](#key-technical-decisions)
- [Infrastructure & Deployment](#infrastructure--deployment)
- [Non-Functional Requirements](#non-functional-requirements)

---

## System Overview

ResumeIQ is an **AI-powered career intelligence platform** that:

1. Accepts PDF resumes and job descriptions from users.
2. Parses and extracts structured data using NLP.
3. Calculates ATS (Applicant Tracking System) compatibility scores.
4. Computes semantic similarity between resumes and job descriptions using sentence transformers stored in pgvector.
5. Identifies skill gaps — missing, matching, and additional skills.
6. Generates personalized career recommendations via Google Gemini.
7. Presents insights through an interactive React dashboard.

---

## Architecture Style

ResumeIQ follows a **polyglot microservices architecture** with three independently deployable services:

| Principle | Implementation |
|-----------|----------------|
| Separation of concerns | Each service owns its domain (auth/orchestration, NLP/ML, UI) |
| Stateless services | JWT-based auth; no server-side session state |
| Async processing | Resume parsing and analysis run as background tasks |
| Contract-first API | OpenAPI spec drives both documentation and frontend types |
| Defense in depth | API key between backend↔AI service; JWT for client↔backend |

---

## Service Inventory

### 1. Frontend (React SPA)
| Property | Value |
|----------|-------|
| Technology | React 18 + TypeScript + Vite + Tailwind CSS + Framer Motion |
| Port | 5173 (dev) / 80 (production via Nginx) |
| State management | Zustand (global auth) + React Query (server state) |
| Forms | React Hook Form + Zod validation |
| Charts | Recharts |
| Animations | Framer Motion |
| **Responsibility** | User interface, form validation, JWT token management, data visualization |

### 2. Backend API (Spring Boot)
| Property | Value |
|----------|-------|
| Technology | Java 17 + Spring Boot 3.2 + Spring Security + Spring Data JPA |
| Port | 8080 |
| Authentication | JWT access token (15 min) + refresh token (7 days, HTTP-only cookie) |
| Database ORM | Hibernate / Spring Data JPA with Flyway migrations |
| HTTP client | WebClient (reactive, for AI service calls) |
| API docs | SpringDoc OpenAPI 3 (`/swagger-ui.html`) |
| **Responsibility** | Authentication, business logic orchestration, file upload, database ownership, AI service integration |

### 3. AI Microservice (FastAPI)
| Property | Value |
|----------|-------|
| Technology | Python 3.11 + FastAPI + Sentence Transformers + spaCy |
| Port | 8000 |
| Authentication | Internal API key (`X-API-Key` header) |
| ML Model | `all-MiniLM-L6-v2` (22M params, 384-dim embeddings, loaded at startup) |
| PDF extraction | pdfplumber (primary) → PyPDF2 (fallback) |
| LLM | Google Gemini API via `google-generativeai` SDK |
| **Responsibility** | PDF text extraction, NLP parsing, embedding generation, ATS scoring, skill gap analysis, Gemini recommendations |

### 4. Database (PostgreSQL + pgvector)
| Property | Value |
|----------|-------|
| Technology | PostgreSQL 16 + pgvector extension |
| Port | 5432 |
| Schema migrations | Flyway (versioned SQL migrations) |
| Vector search | pgvector `<=>` cosine distance operator |
| JSONB | Flexible storage for parsed resume/job data |
| **Responsibility** | Persistent storage, vector similarity search, ACID transactions |

---

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                          CLIENT BROWSER                              │
│                     React SPA (Port 5173)                            │
│         Zustand · React Query · Framer Motion · Recharts             │
└─────────────────────┬───────────────────────────────────────────────┘
                      │  HTTPS + JWT Bearer Token
                      ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    SPRING BOOT BACKEND (Port 8080)                   │
│                                                                       │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────────┐  │
│  │ Auth Module  │  │ Resume Module│  │  Analysis Module          │  │
│  │ /api/v1/auth │  │/api/v1/resumes│  │ /api/v1/analyses          │  │
│  └──────────────┘  └──────────────┘  └──────────────────────────┘  │
│                                                                       │
│  Spring Security (JWT) · Spring Data JPA · Flyway · WebClient        │
└────────────┬────────────────────────────────────┬────────────────────┘
             │  JDBC (HikariCP)                   │  HTTP + X-API-Key
             ▼                                    ▼
┌────────────────────────┐          ┌─────────────────────────────────┐
│  PostgreSQL 16         │          │   FastAPI AI Service (Port 8000) │
│  + pgvector extension  │          │                                   │
│                        │          │  ┌─────────────────────────────┐ │
│  • users               │          │  │ /api/v1/parse/resume        │ │
│  • refresh_tokens      │          │  │ /api/v1/parse/job           │ │
│  • resumes             │          │  │ /api/v1/embed               │ │
│  • job_descriptions    │          │  │ /api/v1/analyze             │ │
│  • analyses            │          │  └─────────────────────────────┘ │
│  • recommendations     │          │                                   │
│                        │          │  SentenceTransformer (MiniLM)     │
│  vector(384) columns   │          │  pdfplumber · spaCy · Gemini API  │
└────────────────────────┘          └─────────────────────────────────┘
```

---

## Data Flow Diagrams

### Resume Upload & Parse Flow

```
User                Frontend         Backend              AI Service        DB
 │                      │               │                     │              │
 │── Upload PDF ────────▶               │                     │              │
 │                      │── POST /resumes/upload ──────────▶  │              │
 │                      │               │                     │              │
 │                      │               │── Save file ─────────────────────▶│
 │                      │               │── Create resume (UPLOADED) ──────▶│
 │                      │               │── @Async: POST /parse/resume ───▶  │
 │                      │               │                     │              │
 │                      │               │◀── ParsedResumeData ─┤              │
 │                      │               │── Update resume (PARSED) ────────▶│
 │                      │               │── Store embedding ───────────────▶│
 │                      │◀── 202 Accepted ┤                    │              │
 │◀── Upload started ───┤               │                     │              │
 │                      │               │                     │              │
 │── Poll status ────────▶              │                     │              │
 │                      │── GET /resumes/{id} ──────────────────────────────▶│
 │                      │◀── status: PARSED ───────────────────────────────│
 │◀── Show parsed data ──┤              │                     │              │
```

### Analysis Pipeline Flow

```
User              Frontend          Backend            AI Service          DB
 │                    │                │                    │               │
 │── Trigger analysis ▶               │                    │               │
 │                    │── POST /analyses ───────────────▶   │               │
 │                    │                │── Create analysis (PENDING) ─────▶│
 │                    │                │── @Async pipeline:              │  │
 │                    │                │── Fetch resume text ─────────────▶│
 │                    │                │── Fetch job text ────────────────▶│
 │                    │                │── POST /analyze ────────────────▶  │
 │                    │                │                    │               │
 │                    │                │                    │ ATS score     │
 │                    │                │                    │ Semantic sim. │
 │                    │                │                    │ Skill gap     │
 │                    │                │◀── AnalysisResponse ┤               │
 │                    │                │── Store results (COMPLETED) ─────▶│
 │                    │◀── 202 Accepted ┤                    │               │
 │◀── "Analysis running" ┤             │                    │               │
 │                    │                │                    │               │
 │── Poll / view ──────▶               │                    │               │
 │                    │── GET /analyses/{id} ─────────────────────────────▶│
 │                    │◀── Full result with scores ──────────────────────│  │
 │◀── Show results ────┤               │                    │               │
```

---

## Database Schema

### Entity Relationship Diagram

```
┌─────────────────────┐        ┌──────────────────────────┐
│       users         │        │     refresh_tokens        │
├─────────────────────┤        ├──────────────────────────┤
│ id (UUID) PK        │──────┐ │ id (UUID) PK             │
│ email (VARCHAR) UQ  │      └▶│ user_id (UUID) FK        │
│ password (VARCHAR)  │        │ token (TEXT) UQ           │
│ first_name          │        │ expires_at (TIMESTAMPTZ) │
│ last_name           │        │ revoked (BOOLEAN)        │
│ role (VARCHAR)      │        │ created_at               │
│ is_active (BOOLEAN) │        └──────────────────────────┘
│ created_at          │
│ updated_at          │
└────────┬────────────┘
         │ 1:N
         ▼
┌─────────────────────────┐      ┌──────────────────────────────┐
│        resumes          │      │      job_descriptions         │
├─────────────────────────┤      ├──────────────────────────────┤
│ id (UUID) PK            │      │ id (UUID) PK                 │
│ user_id (UUID) FK       │      │ user_id (UUID) FK            │
│ file_name (VARCHAR)     │      │ title (VARCHAR)              │
│ file_path (VARCHAR)     │      │ company (VARCHAR)            │
│ file_size (BIGINT)      │      │ raw_text (TEXT)              │
│ status (VARCHAR)        │      │ extracted_skills (JSONB)     │
│ parsed_data (JSONB)     │      │ experience_level (VARCHAR)   │
│ embedding (vector(384)) │      │ embedding (vector(384))      │
│ created_at              │      │ created_at                   │
│ updated_at              │      │ updated_at                   │
└──────────┬──────────────┘      └───────────────┬──────────────┘
           │                                      │
           └──────────────┬───────────────────────┘
                          │ N:1 each
                          ▼
           ┌──────────────────────────────┐
           │          analyses            │
           ├──────────────────────────────┤
           │ id (UUID) PK                 │
           │ user_id (UUID) FK            │
           │ resume_id (UUID) FK          │
           │ job_description_id (UUID) FK │
           │ status (VARCHAR)             │
           │ result (JSONB)               │
           │ created_at                   │
           │ updated_at                   │
           └──────────────┬───────────────┘
                          │ 1:N
                          ▼
           ┌──────────────────────────────┐
           │       recommendations        │
           ├──────────────────────────────┤
           │ id (UUID) PK                 │
           │ analysis_id (UUID) FK        │
           │ user_id (UUID) FK            │
           │ type (VARCHAR)               │
           │ content (JSONB)              │
           │ created_at                   │
           └──────────────────────────────┘
```

### JSONB Schemas

**`resumes.parsed_data`**:
```json
{
  "fullName": "John Doe",
  "email": "john@example.com",
  "phone": "+1-555-0100",
  "summary": "Senior software engineer...",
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
    { "degree": "B.S. Computer Science", "institution": "MIT", "year": "2018" }
  ]
}
```

**`analyses.result`**:
```json
{
  "overallScore": 78,
  "atsScore": {
    "total": 72,
    "keywordMatch": 68,
    "formatScore": 85,
    "sectionScore": 70
  },
  "semanticScore": 82.4,
  "skillGap": {
    "matching": ["Java", "Spring Boot", "REST APIs"],
    "missing": ["Kubernetes", "AWS"],
    "additional": ["Python", "FastAPI"]
  },
  "recommendations": [
    "Add Kubernetes experience to stand out",
    "Highlight cloud deployment work"
  ]
}
```

---

## API Contract

### Base URL
- **Development**: `http://localhost:8080/api/v1`
- **Docs**: `http://localhost:8080/swagger-ui.html`

### Endpoint Summary

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `POST` | `/auth/register` | None | Create a new user account |
| `POST` | `/auth/login` | None | Authenticate; returns JWT tokens |
| `POST` | `/auth/refresh` | Cookie | Refresh the access token |
| `POST` | `/auth/logout` | JWT | Revoke refresh token |
| `GET`  | `/users/me` | JWT | Get current user profile |
| `PUT`  | `/users/me` | JWT | Update current user profile |
| `POST` | `/resumes/upload` | JWT | Upload a PDF resume |
| `GET`  | `/resumes` | JWT | List user's resumes (paginated) |
| `GET`  | `/resumes/{id}` | JWT | Get resume with parsed data |
| `DELETE` | `/resumes/{id}` | JWT | Delete a resume |
| `POST` | `/jobs` | JWT | Create a job description |
| `GET`  | `/jobs` | JWT | List user's job descriptions |
| `GET`  | `/jobs/{id}` | JWT | Get job description details |
| `PUT`  | `/jobs/{id}` | JWT | Update a job description |
| `DELETE` | `/jobs/{id}` | JWT | Delete a job description |
| `POST` | `/analyses` | JWT | Trigger a resume analysis |
| `GET`  | `/analyses` | JWT | List analyses (paginated) |
| `GET`  | `/analyses/{id}` | JWT | Get full analysis result |
| `POST` | `/recommendations/generate` | JWT | Generate AI recommendations |
| `GET`  | `/recommendations` | JWT | List recommendations |
| `GET`  | `/dashboard/stats` | JWT | Get dashboard aggregate stats |

### Standard Response Envelope

**Success (200/201)**:
```json
{
  "data": { ... },
  "message": "Operation successful"
}
```

**Error (4xx/5xx)**:
```json
{
  "timestamp": "2026-11-02T15:30:00",
  "status": 400,
  "error": "Validation Failed",
  "message": "Request validation failed",
  "path": "/api/v1/auth/register",
  "validationErrors": {
    "email": "Invalid email address",
    "password": "Must be at least 8 characters"
  }
}
```

---

## Security Architecture

```
┌─────────┐                   ┌──────────────┐                ┌────────────┐
│ Browser │   Bearer JWT      │   Backend    │   X-API-Key    │ AI Service │
│         │ ─────────────────▶│   (8080)     │ ─────────────▶ │   (8000)   │
│         │                   │              │                │            │
│         │   HTTP-only       │              │                │            │
│         │   Refresh Cookie  │              │                │            │
└─────────┘ ◀─────────────── └──────────────┘                └────────────┘
```

### JWT Token Design

| Property | Access Token | Refresh Token |
|----------|-------------|---------------|
| Lifetime | 15 minutes | 7 days |
| Storage | Memory / localStorage | HTTP-only cookie |
| Payload | `userId`, `email`, `roles` | Opaque UUID reference |
| Rotation | On every refresh | On use (sliding) |
| Revocation | Short-lived (no revocation needed) | DB-backed, revocable |

### Password Security
- Hashed with **BCrypt** (strength 12) — ~250ms hash time
- Minimum 8 characters enforced via `@Size` + frontend Zod validation
- No plaintext passwords anywhere in logs or responses

### AI Service API Key
- Static shared secret (`AI_SERVICE_API_KEY`) in environment variables
- Validated on every request via `X-API-Key` header
- Not accessible from the public internet (Docker network isolation)

---

## Key Technical Decisions

### 1. Sentence Transformer Choice: `all-MiniLM-L6-v2`
**Decision**: Use `all-MiniLM-L6-v2` for semantic embedding.

**Rationale**:
- 22M parameters — very small, fast CPU inference (~10ms per encode)
- 384-dimension output — good quality/size tradeoff for pgvector storage
- Top performance on semantic similarity benchmarks relative to its size
- No GPU required for development; production can use GPU for throughput

**Alternative considered**: `all-mpnet-base-v2` (768-dim, higher quality but 2× slower and larger pgvector index).

### 2. pgvector for Similarity Search
**Decision**: Store 384-dim embeddings in PostgreSQL using the `pgvector` extension.

**Rationale**:
- Avoids a dedicated vector database (Pinecone, Weaviate) — keeps the stack simple
- Cosine distance (`<=>`) queries are fast enough at MVP scale (<10K resumes)
- HNSW index (`CREATE INDEX ... USING hnsw`) scales to millions of vectors when needed
- One less infrastructure component to operate and secure

**Alternative considered**: Milvus/Qdrant (more scalable but significant operational overhead for MVP).

### 3. Async Resume Processing with `@Async`
**Decision**: Parse and embed resumes asynchronously using Spring's `@Async` with a `ThreadPoolTaskExecutor`.

**Rationale**:
- PDF parsing + embedding can take 5–30 seconds — unacceptable for a synchronous HTTP response
- Frontend polls `GET /resumes/{id}` to check status (UPLOADED → PARSING → PARSED → FAILED)
- Simple to implement; no message broker needed at MVP scale

**Alternative considered**: Kafka/RabbitMQ (better durability and decoupling but significant complexity for a solo/small team MVP).

### 4. Monorepo Structure
**Decision**: All services in a single Git repository.

**Rationale**:
- Easier to manage for a solo developer or small team
- Atomic commits spanning frontend + backend changes
- Single CI pipeline for the full stack
- Clear service boundaries within the repo prevent the coupling problem of a true monolith

### 5. Flyway for Database Migrations
**Decision**: Flyway with versioned SQL migration scripts.

**Rationale**:
- SQL-first migrations give full control over schema
- Works well with `pgvector` DDL that JPA cannot generate
- Version-controlled schema history in the codebase
- Simple to understand — no XML/YAML DSL, just SQL

### 6. ATS Scoring Algorithm Design
**Decision**: Composite score with four weighted components.

| Component | Weight | Rationale |
|-----------|--------|-----------|
| Keyword match | 40% | Most impactful for real ATS systems |
| Section completeness | 25% | ATS systems penalise missing sections |
| Format compliance | 20% | Bullets, headers, length matter |
| Length/readability | 15% | Too short or too long hurts scores |

Weights are **configurable** (environment variable or database config) so users can tune them per industry.

---

## Infrastructure & Deployment

### Development (Local)
```
docker compose -f docker/docker-compose.db-only.yml up -d  # Just the DB
cd backend    && mvn spring-boot:run                        # Backend on :8080
cd ai-service && uvicorn app.main:app --reload             # AI on :8000
cd frontend   && npm run dev                               # Frontend on :5173
```

### Full Stack with Docker Compose
```
docker compose -f docker/docker-compose.yml up -d
```

Brings up all four services with health checks and dependency ordering.

### Production Considerations
- Multi-stage Dockerfiles minimize image sizes (backend ~180MB, AI service ~900MB with model)
- All services run as non-root users
- Environment variables injected at runtime — no secrets in images
- Health checks on all services for orchestration (Docker Swarm / Kubernetes)
- Model weights cached in a named Docker volume to avoid re-downloading

---

## Non-Functional Requirements

| Requirement | Target | Mechanism |
|------------|--------|-----------|
| API response time | < 500ms (p95) for non-analysis endpoints | HikariCP pool, JPA query optimization |
| Analysis time | < 30s end-to-end | Async + optimised model inference |
| Embedding generation | < 5s per document | MiniLM model, batch encoding |
| Concurrent users (MVP) | 100 simultaneous | ThreadPoolExecutor (10 threads), HikariCP (10 connections) |
| File upload limit | 10 MB per PDF | Spring multipart + Nginx config |
| Test coverage | Backend ≥ 80%, AI ≥ 75% | JUnit 5 + pytest, enforced in CI |
| Security | OWASP Top 10 | JWT, BCrypt, input validation, security headers |
| Availability (MVP) | 99% uptime | Docker restart policies, health checks |

---

> **Next Step**: Phase 1 — Authentication & Core Backend.
> See [ROADMAP.md](ROADMAP.md) for the full development plan.

