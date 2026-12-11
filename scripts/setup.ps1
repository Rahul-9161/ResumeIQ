# ============================================================
# ResumeIQ – Windows Setup Script (PowerShell)
# ============================================================

Write-Host "╔══════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║      ResumeIQ Setup Script           ║" -ForegroundColor Cyan
Write-Host "╚══════════════════════════════════════╝" -ForegroundColor Cyan
Write-Host ""

# ── Check prerequisites ──────────────────────────────────────
$errors = @()

function Check-Command($cmd, $name, $url) {
    if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) {
        Write-Host "  ✗ $name not found. Install from: $url" -ForegroundColor Red
        $script:errors += $name
    } else {
        $ver = & $cmd --version 2>&1 | Select-Object -First 1
        Write-Host "  ✓ $name — $ver" -ForegroundColor Green
    }
}

Write-Host "Checking prerequisites..." -ForegroundColor Yellow
Check-Command "java"   "Java 17+"   "https://adoptium.net/"
Check-Command "mvn"    "Maven 3.9+" "https://maven.apache.org/"
Check-Command "node"   "Node.js 18+" "https://nodejs.org/"
Check-Command "python" "Python 3.11+" "https://www.python.org/"
Check-Command "docker" "Docker"     "https://docker.com/"
Check-Command "git"    "Git"        "https://git-scm.com/"

if ($errors.Count -gt 0) {
    Write-Host ""
    Write-Host "Please install the missing tools above and re-run this script." -ForegroundColor Red
    exit 1
}

# ── Copy .env ───────────────────────────────────────────────
Write-Host ""
Write-Host "Setting up environment..." -ForegroundColor Yellow
if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "  ✓ Created .env from .env.example" -ForegroundColor Green
    Write-Host "  ⚠  Edit .env and set your JWT_SECRET and DB_PASSWORD before starting." -ForegroundColor Yellow
} else {
    Write-Host "  ✓ .env already exists" -ForegroundColor Green
}

# ── Start database ───────────────────────────────────────────
Write-Host ""
Write-Host "Starting PostgreSQL + pgvector..." -ForegroundColor Yellow
docker compose -f docker/docker-compose.db-only.yml up -d
Start-Sleep -Seconds 5
Write-Host "  ✓ Database started on port 5432" -ForegroundColor Green

# ── Install frontend dependencies ────────────────────────────
Write-Host ""
Write-Host "Installing frontend dependencies..." -ForegroundColor Yellow
Set-Location frontend
npm install --silent
Set-Location ..
Write-Host "  ✓ Frontend dependencies installed" -ForegroundColor Green

# ── Install AI service dependencies ─────────────────────────
Write-Host ""
Write-Host "Installing AI service dependencies..." -ForegroundColor Yellow
Set-Location ai-service
if (-not (Test-Path "venv")) {
    python -m venv venv
}
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt -q
Set-Location ..
Write-Host "  ✓ AI service dependencies installed" -ForegroundColor Green

# ── Done ─────────────────────────────────────────────────────
Write-Host ""
Write-Host "╔══════════════════════════════════════════════════════╗" -ForegroundColor Green
Write-Host "║  Setup complete! Start services with:                ║" -ForegroundColor Green
Write-Host "║                                                      ║" -ForegroundColor Green
Write-Host "║  Backend:    cd backend && mvn spring-boot:run       ║" -ForegroundColor Green
Write-Host "║  AI Service: cd ai-service && uvicorn app.main:app   ║" -ForegroundColor Green
Write-Host "║  Frontend:   cd frontend && npm run dev              ║" -ForegroundColor Green
Write-Host "║                                                      ║" -ForegroundColor Green
Write-Host "║  Or use Docker: docker compose -f docker/docker-compose.yml up ║" -ForegroundColor Green
Write-Host "╚══════════════════════════════════════════════════════╝" -ForegroundColor Green
