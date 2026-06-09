#!/usr/bin/env bash

set -e

VENV_DIR="venv"
PYTHON=${PYTHON:-python3}

echo ""
echo "KYC Auto - Environment Setup"
echo "----------------------------------------"

PYTHON_VERSION=$($PYTHON --version 2>&1)
echo "Using: $PYTHON_VERSION"

if [ ! -d "$VENV_DIR" ]; then
    echo "Creating virtual environment in $VENV_DIR ..."
    $PYTHON -m venv $VENV_DIR
else
    echo "Virtual environment already exists at $VENV_DIR"
fi

source "$VENV_DIR/bin/activate"
pip install --upgrade pip --quiet

echo "Installing dependencies from requirements.txt ..."
pip install -r requirements.txt --quiet

if [ ! -f ".env" ]; then
    cp .env.example .env
    echo ".env created from .env.example"
else
    echo ".env already exists"
fi

echo ""
echo "Setup complete."
echo "Run ./start.sh to launch the UI."
