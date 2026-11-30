#!/usr/bin/env bash
# =============================================================
# VYDRAX Platform — Development Environment Setup
# Run from the project root: bash infrastructure/scripts/setup.sh
# =============================================================

set -e

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m' # No Colour

info()    { echo -e "${CYAN}[INFO]${NC}  $*"; }
success() { echo -e "${GREEN}[OK]${NC}    $*"; }
warn()    { echo -e "${YELLOW}[WARN]${NC}  $*"; }
error()   { echo -e "${RED}[ERROR]${NC} $*" >&2; }

# ---------------------------------------------------------------------------
# 1. Check Python 3.10+
# ---------------------------------------------------------------------------
info "Checking Python version..."

if ! command -v python3 &>/dev/null; then
    error "python3 not found. Install Python 3.10 or later and re-run this script."
    exit 1
fi

PY_VERSION=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
PY_MAJOR=$(echo "$PY_VERSION" | cut -d. -f1)
PY_MINOR=$(echo "$PY_VERSION" | cut -d. -f2)

if [ "$PY_MAJOR" -lt 3 ] || { [ "$PY_MAJOR" -eq 3 ] && [ "$PY_MINOR" -lt 10 ]; }; then
    error "Python 3.10+ is required. Found Python $PY_VERSION."
    exit 1
fi

success "Python $PY_VERSION found."

# ---------------------------------------------------------------------------
# 2. Check Node 18+
# ---------------------------------------------------------------------------
info "Checking Node.js version..."

if ! command -v node &>/dev/null; then
    error "node not found. Install Node.js 18 or later and re-run this script."
    exit 1
fi

NODE_VERSION=$(node --version | sed 's/v//')
NODE_MAJOR=$(echo "$NODE_VERSION" | cut -d. -f1)

if [ "$NODE_MAJOR" -lt 18 ]; then
    error "Node.js 18+ is required. Found Node.js $NODE_VERSION."
    exit 1
fi

success "Node.js $NODE_VERSION found."

# ---------------------------------------------------------------------------
# 3. Backend .env
# ---------------------------------------------------------------------------
if [ ! -f "backend/.env" ]; then
    if [ -f "backend/.env.example" ]; then
        cp backend/.env.example backend/.env
        success "Created backend/.env from .env.example"
    else
        warn "backend/.env.example not found — skipping .env creation."
    fi
else
    info "backend/.env already exists, skipping."
fi

# ---------------------------------------------------------------------------
# 4. Root .env
# ---------------------------------------------------------------------------
if [ ! -f ".env" ]; then
    if [ -f ".env.example" ]; then
        cp .env.example .env
        success "Created .env from .env.example"
    else
        info "No root .env.example found — skipping root .env creation."
    fi
else
    info "Root .env already exists, skipping."
fi

# ---------------------------------------------------------------------------
# 5. Python virtual environment + dependencies
# ---------------------------------------------------------------------------
info "Setting up Python virtual environment..."

if [ ! -d "backend/.venv" ]; then
    python3 -m venv backend/.venv
    success "Created virtual environment at backend/.venv"
else
    info "Virtual environment already exists, skipping creation."
fi

# Activate venv
# shellcheck disable=SC1091
source backend/.venv/bin/activate

info "Installing Python dependencies..."
pip install --quiet --upgrade pip
pip install --quiet -r backend/requirements.txt
success "Python dependencies installed."

# ---------------------------------------------------------------------------
# 6. Database migrations
# ---------------------------------------------------------------------------
info "Running Alembic migrations..."
(cd backend && alembic upgrade head)
success "Database migrations applied."

# ---------------------------------------------------------------------------
# 7. Seed demo data
# ---------------------------------------------------------------------------
info "Seeding demo data..."
(cd backend && python -m app.services.seed_service)
success "Demo data seeded."

# ---------------------------------------------------------------------------
# 8. Frontend dependencies
# ---------------------------------------------------------------------------
info "Installing frontend dependencies..."
(cd frontend && npm install)
success "Frontend dependencies installed."

# ---------------------------------------------------------------------------
# Done
# ---------------------------------------------------------------------------
echo ""
echo -e "${GREEN}✅ Setup complete!${NC}"
echo ""
echo -e "  Start the backend:  ${CYAN}cd backend && uvicorn app.main:app --reload${NC}"
echo -e "  Start the frontend: ${CYAN}cd frontend && npm run dev${NC}"
echo ""
echo -e "  Backend URL:        ${CYAN}http://localhost:8000${NC}"
echo -e "  Frontend URL:       ${CYAN}http://localhost:5173${NC}"
echo -e "  API Docs:           ${CYAN}http://localhost:8000/docs${NC}"
echo -e "  Health Check:       ${CYAN}http://localhost:8000/health${NC}"
echo ""
echo -e "  Demo credentials:   ${YELLOW}admin@vydrax.demo / Admin@123${NC}"
echo ""
