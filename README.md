z
# 🧠 ResumeIQ – AI Career Intelligence Platform

[![Java](https://img.shields.io/badge/Java-17-ED8B00?style=for-the-badge&logo=openjdk&logoColor=white)](https://openjdk.org/)
[![Spring Boot](https://img.shields.io/badge/Spring_Boot-3.2-6DB33F?style=for-the-badge&logo=spring-boot&logoColor=white)](https://spring.io/projects/spring-boot)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.109-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.3-3178C6?style=for-the-badge&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://docs.docker.com/compose/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)](LICENSE)

**ResumeIQ** is an AI-powered career intelligence platform that analyzes resumes against job descriptions, provides ATS compatibility scoring, extracts and matches skills using NLP, and delivers personalized career recommendations powered by Google Gemini.

---

## 🏗️ Architecture Overview

ResumeIQ follows a **microservices architecture** with three core services:

| Service | Technology | Port | Description |
|---------|-----------|------|-------------|
| **Frontend** | React 18 + TypeScript + Vite | `5173` | Modern SPA with Tailwind CSS |
| **Backend API** | Spring Boot 3.2 + Java 17 | `8080` | REST API, auth, orchestration |
| **AI Service** | FastAPI + Python 3.11 | `8000` | NLP, ML models, Gemini integration |
| **Database** | PostgreSQL 16 + pgvector | `5432` | Persistent storage with vector search |

```
┌──────────┐     ┌──────────────┐     ┌─────────────┐
│ Frontend │────▶│  Backend API │────▶│  AI Service  │
│  (React) │     │ (Spring Boot)│     │  (FastAPI)   │
└──────────┘     └──────┬───────┘     └──────────────┘
                        │
                 ┌──────▼───────┐
                 │  PostgreSQL  │
                 │  + pgvector  │
                 └──────────────┘
```

## ✨ Key Features

- **📄 Resume Parsing** – Extract structured data from PDF resumes using NLP
- **📊 ATS Scoring** – Evaluate resume compatibility with Applicant Tracking Systems
- **🔍 Semantic Matching** – Compare resumes against job descriptions using sentence transformers
- **🛠️ Skill Extraction** – Identify and categorize technical and soft skills
- **🤖 AI Recommendations** – Get career advice and resume improvements via Google Gemini
- **🔐 Secure Auth** – JWT-based authentication with refresh tokens
- **📈 Analytics Dashboard** – Visual insights into resume strengths and improvement areas

## 📋 Prerequisites

Ensure you have the following installed:

- **Java 17+** (JDK, e.g., Eclipse Temurin)
- **Maven 3.9+**
- **Node.js 18+** and **npm 9+**
- **Python 3.11+** and **pip**
- **Docker** and **Docker Compose**
- **Git**

## 🚀 Quick Start

### Option 1: Docker Compose (Recommended)

```bash
# Clone the repository
git clone https://github.com/your-username/ResumeIQ.git
cd ResumeIQ

# Copy environment files
cp .env.example .env

# Start all services
docker compose -f docker/docker-compose.yml up -d

# Access the application
# Frontend:  http://localhost:5173
# Backend:   http://localhost:8080
# AI Service: http://localhost:8000/docs
```

### Option 2: Manual Setup

```bash
# Clone and setup
git clone https://github.com/your-username/ResumeIQ.git
cd ResumeIQ

# Run the setup script
# Linux/macOS:
chmod +x scripts/setup.sh && ./scripts/setup.sh

# Windows (PowerShell):
.\scripts\setup.ps1

# Start services individually (each in a separate terminal):

# 1. Database (Docker)
docker run -d --name resumeiq-db \
  -e POSTGRES_DB=resumeiq \
  -e POSTGRES_USER=resumeiq_user \
  -e POSTGRES_PASSWORD=your_secure_password \
  -p 5432:5432 pgvector/pgvector:pg16

# 2. Backend
cd backend && mvn spring-boot:run -Dspring-boot.run.profiles=dev

# 3. AI Service
cd ai-service && uvicorn app.main:app --reload --port 8000

# 4. Frontend
cd frontend && npm run dev
```

## 📁 Project Structure

```
ResumeIQ/
├── frontend/          # React 18 + TypeScript + Vite + Tailwind CSS
├── backend/           # Spring Boot 3.2 REST API (Java 17)
├── ai-service/        # FastAPI AI/ML microservice (Python 3.11)
├── docker/            # Docker Compose configuration
├── scripts/           # Setup and utility scripts
├── docs/              # Architecture and API documentation
└── README.md
```

## 🧪 Running Tests

```bash
# Backend tests
cd backend && mvn test

# AI Service tests
cd ai-service && pytest

# Frontend tests
cd frontend && npm test
```

## 🤝 Contributing

Contributions are welcome! Please follow these steps:

1. **Fork** the repository
2. **Create** a feature branch (`git checkout -b feature/amazing-feature`)
3. **Commit** your changes (`git commit -m 'Add amazing feature'`)
4. **Push** to the branch (`git push origin feature/amazing-feature`)
5. **Open** a Pull Request

### Development Guidelines

- Follow the existing code style and conventions
- Write unit tests for new features
- Update documentation as needed
- Keep commits atomic and well-described
- Ensure all tests pass before submitting a PR

## 📄 License

This project is licensed under the **MIT License** – see the [LICENSE](LICENSE) file for details.

---

<p align="center">Built with ❤️ by the ResumeIQ Team</p>
