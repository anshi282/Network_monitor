#!/usr/bin/env bash
# run.sh — One-click launcher for NETWATCH
# Usage: ./run.sh

set -e
cd "$(dirname "$0")"

VENV_DIR="venv"

echo "=== NETWATCH Launcher ==="

# Create venv if it doesn't exist
if [ ! -d "$VENV_DIR" ]; then
    echo "[+] Creating virtual environment..."
    python3 -m venv "$VENV_DIR"
fi

# Activate venv
source "$VENV_DIR/bin/activate"

# Install / upgrade dependencies silently
echo "[+] Checking dependencies..."
pip install -q -r requirements.txt

# Launch
echo "[+] Starting NETWATCH..."
python main.py
