#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# KYC Autopilot — venv setup script
# Creates a Python virtual environment and installs all dependencies.
# Run once: ./setup.sh
# ─────────────────────────────────────────────────────────────────────────────

set -e

VENV_DIR="venv"
PYTHON=${PYTHON:-python3}

echo ""
echo "🔧  KYC Autopilot — Environment Setup"
echo "────────────────────────────────────────"

# Check Python version
PYTHON_VERSION=$($PYTHON --version 2>&1)
echo "✓  Using: $PYTHON_VERSION"

# Create venv if it doesn't exist
if [ ! -d "$VENV_DIR" ]; then
    echo "→  Creating virtual environment in $VENV_DIR ..."
    $PYTHON -m venv $VENV_DIR
    echo "✓  Virtual environment created"
else
    echo "✓  Virtual environment already exists at $VENV_DIR"
fi

# Activate
source $VENV_DIR/bin/activate

# Upgrade pip silently
pip install --upgrade pip --quiet

# Install dependencies
echo "→  Installing dependencies from requirements.txt ..."
pip install -r requirements.txt --quiet
echo "✓  Dependencies installed"

# Copy .env if not present
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo "✓  .env created from .env.example — edit it to add your Azure keys"
else
    echo "✓  .env already exists"
fi

echo ""
echo "────────────────────────────────────────"
echo "✅  Setup complete!"
echo ""
echo "   To activate the venv manually:"
echo "   source venv/bin/activate"
echo ""
echo "   To start the app:"
echo "   ./start.sh"
echo ""
