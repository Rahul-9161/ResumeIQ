#!/usr/bin/env bash
# ============================================================
# ResumeIQ – Linux/macOS Setup Script
# ============================================================
set -euo pipefail

GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; CYAN='\033[0;36m'; NC='\033[0m'

echo -e "${CYAN}╔══════════════════════════════════════╗${NC}"
echo -e "${CYAN}║      ResumeIQ Setup Script           ║${NC}"
echo -e "${CYAN}╚══════════════════════════════════════╝${NC}"
echo ""

# ── Check prerequisites ──────────────────────────────────────
ERRORS=()

check_cmd() {
    local cmd=$1 name=$2 url=$3
    if ! command -v "$cmd" &>/dev/null; then
        echo -e "  ${RED}✗ $name not found. Install from: $url${NC}"
        ERRORS+=("$name")
    else
        local ver; ver=$("$cmd" --version 2>&1 | head -1)
        echo -e "  ${GREEN}✓ $name — $ver${NC}"
    fi
}

echo -e "${YELLOW}Checking prerequisites...${NC}"
check_cmd java   "Java 17+"    "https://adoptium.net/"
check_cmd mvn    "Maven 3.9+"  "https://maven.apache.org/"
check_cmd node   "Node.js 18+" "https://nodejs.org/"
check_cmd python3 "Python 3.11+" "https://www.python.org/"
check_cmd docker "Docker"      "https://docker.com/"
check_cmd git    "Git"         "https://git-scm.com/"

if [ ${#ERRORS[@]} -gt 0 ]; then
    echo ""
    echo -e "${RED}Please install the missing tools and re-run this script.${NC}"
    exit 1
fi

# ── Copy .env ───────────────────────────────────────────────
echo ""
echo -e "${YELLOW}Setting up environment...${NC}"
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo -e "  ${GREEN}✓ Created .env from .env.example${NC}"
    echo -e "  ${YELLOW}⚠  Edit .env and set JWT_SECRET and DB_PASSWORD.${NC}"
else
    echo -e "  ${GREEN}✓ .env already exists${NC}"
fi

# ── Start database ───────────────────────────────────────────
echo ""
echo -e "${YELLOW}Starting PostgreSQL + pgvector...${NC}"
docker compose -f docker/docker-compose.db-only.yml up -d
sleep 5
echo -e "  ${GREEN}✓ Database started on port 5432${NC}"

# ── Frontend deps ────────────────────────────────────────────
echo ""
echo -e "${YELLOW}Installing frontend dependencies...${NC}"
cd frontend && npm install --silent && cd ..
echo -e "  ${GREEN}✓ Frontend dependencies installed${NC}"

# ── AI service deps ──────────────────────────────────────────
echo ""
echo -e "${YELLOW}Installing AI service dependencies...${NC}"
cd ai-service
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt -q
cd ..
echo -e "  ${GREEN}✓ AI service dependencies installed${NC}"

# ── Done ─────────────────────────────────────────────────────
echo ""
echo -e "${GREEN}╔════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║  Setup complete! Start services:               ║${NC}"
echo -e "${GREEN}║  Backend:   cd backend && mvn spring-boot:run  ║${NC}"
echo -e "${GREEN}║  AI Svc:    cd ai-service && uvicorn app.main:app ║${NC}"
echo -e "${GREEN}║  Frontend:  cd frontend && npm run dev         ║${NC}"
echo -e "${GREEN}║  OR: docker compose -f docker/docker-compose.yml up ║${NC}"
echo -e "${GREEN}╚════════════════════════════════════════════════╝${NC}"
