#!/usr/bin/env bash

set -e

VENV_DIR="venv"
PORT=${PORT:-8505}

echo ""
echo "KYC Auto - Starting"
echo "----------------------------------------"

if [ ! -d "$VENV_DIR" ]; then
    echo "No virtual environment found. Running setup first..."
    bash setup.sh
fi

source "$VENV_DIR/bin/activate"

find . -type d -name "__pycache__" -not -path "./venv/*" -exec rm -rf {} + 2>/dev/null || true
find . -name "*.pyc" -not -path "./venv/*" -delete 2>/dev/null || true
find . -name "*.pyo" -not -path "./venv/*" -delete 2>/dev/null || true
rm -rf .pytest_cache .ruff_cache .mypy_cache .streamlit/cache 2>/dev/null || true

if [ -f ".env" ]; then
    set -a
    . ./.env
    set +a
fi

echo "Starting Streamlit UI on http://localhost:$PORT"

streamlit run ui.py \
    --server.port "$PORT" \
    --server.address localhost \
    --server.headless false \
    --browser.gatherUsageStats false
