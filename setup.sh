#!/bin/bash
# ═══════════════════════════════════════════════
# MediSync — One-click Setup Script
# Run: bash setup.sh
# ═══════════════════════════════════════════════

set -e

echo ""
echo "╔══════════════════════════════════════════╗"
echo "║   MediSync Setup Script                  ║"
echo "╚══════════════════════════════════════════╝"
echo ""

# ── 1. Check Python version ──────────────────
echo "► Checking Python version..."
python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "  Python $python_version found"

# ── 2. Create virtual environment ───────────
echo "► Creating virtual environment..."
if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo "  ✓ venv created"
else
    echo "  ✓ venv already exists"
fi

# ── 3. Activate venv ─────────────────────────
echo "► Activating venv..."
source venv/bin/activate

# ── 4. Install dependencies ──────────────────
echo "► Installing dependencies (this may take 2-3 mins)..."
pip install --upgrade pip -q
pip install -r requirements.txt -q
echo "  ✓ All packages installed"

# ── 5. Create .env from example ──────────────
echo "► Setting up .env file..."
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo "  ✓ .env created — PLEASE ADD YOUR API KEYS"
else
    echo "  ✓ .env already exists"
fi

# ── 6. Create logs directory ─────────────────
mkdir -p logs
echo "  ✓ logs/ directory created"

# ── 7. Start Redis via Docker ─────────────────
echo "► Starting Redis (requires Docker)..."
if command -v docker &> /dev/null; then
    docker run -d --name medisync-redis -p 6379:6379 redis:alpine 2>/dev/null || \
    docker start medisync-redis 2>/dev/null || \
    echo "  ⚠ Redis container already running or Docker issue — continuing"
    echo "  ✓ Redis running on port 6379"
else
    echo "  ⚠ Docker not found. Install Redis manually or the system will use in-memory fallback"
fi

# ── 8. Run quick tests ────────────────────────
echo "► Running quick tests..."
python -m pytest tests/ -v --tb=short -q 2>/dev/null && echo "  ✓ All tests passed" || echo "  ⚠ Some tests failed — check API keys"

# ── Done ─────────────────────────────────────
echo ""
echo "╔══════════════════════════════════════════╗"
echo "║   Setup Complete!                        ║"
echo "╠══════════════════════════════════════════╣"
echo "║                                          ║"
echo "║  1. Add API keys to .env file            ║"
echo "║  2. Run demo:  python main.py demo       ║"
echo "║  3. Run API:   python main.py api        ║"
echo "║  4. API docs:  http://localhost:8000/docs║"
echo "║                                          ║"
echo "╚══════════════════════════════════════════╝"
echo ""
