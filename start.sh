#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# KYC Autopilot — one-click start
# Cleans Python + Streamlit caches, activates venv, starts Streamlit UI
# Usage: ./start.sh
# ─────────────────────────────────────────────────────────────────────────────

set -e

VENV_DIR="venv"

echo ""
echo "🚀  KYC Autopilot — Starting"
echo "────────────────────────────────────────"

# ── 1. Check venv exists ──────────────────────────────────────────────────────
if [ ! -d "$VENV_DIR" ]; then
    echo "⚠️   No virtual environment found. Running setup first..."
    bash setup.sh
fi

# ── 2. Activate venv ─────────────────────────────────────────────────────────
source $VENV_DIR/bin/activate
echo "✓  Virtual environment activated"

# ── 3. Clean Python cache ─────────────────────────────────────────────────────
echo "→  Cleaning Python cache..."
find . -type d -name "__pycache__" -not -path "./venv/*" -exec rm -rf {} + 2>/dev/null || true
find . -name "*.pyc" -not -path "./venv/*" -delete 2>/dev/null || true
find . -name "*.pyo" -not -path "./venv/*" -delete 2>/dev/null || true
echo "✓  Python cache cleared"

# ── 4. Clean Streamlit cache ──────────────────────────────────────────────────
echo "→  Cleaning Streamlit cache..."
rm -rf ~/.streamlit/cache 2>/dev/null || true
rm -rf .streamlit/cache 2>/dev/null || true
# Clear Streamlit's internal file watcher cache
find . -name ".streamlit" -type d -not -path "./venv/*" -exec rm -rf {}/.cache \; 2>/dev/null || true
echo "✓  Streamlit cache cleared"

# ── 5. Clean pytest / ruff / mypy caches ─────────────────────────────────────
rm -rf .pytest_cache .ruff_cache .mypy_cache 2>/dev/null || true
echo "✓  Tool caches cleared"

# ── 6. Load .env ──────────────────────────────────────────────────────────────
if [ -f ".env" ]; then
    # Only export lines that are key=value (skip comments and blank lines)
    export $(grep -v '^\s*#' .env | grep -v '^\s*$' | xargs)
    echo "✓  Environment variables loaded from .env"
else
    echo "⚠️   No .env file found — using defaults (offline demo mode)"
fi

# ── 7. Start Streamlit ────────────────────────────────────────────────────────
echo ""
echo "────────────────────────────────────────"
echo "🌐  Starting Streamlit UI on http://localhost:8502"
echo "    Press Ctrl+C to stop"
echo "────────────────────────────────────────"
echo ""

streamlit run ui.py \
    --server.port 8503 \
    --server.address localhost \
    --server.headless false \
    --browser.gatherUsageStats false
