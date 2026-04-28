#!/bin/bash
# Barrack Hill Monitoring System — One-time setup script
# Run this once after cloning the repository.

set -e

echo ""
echo "============================================"
echo "  Barrack Hill Monitoring System — Setup"
echo "============================================"
echo ""

# Check Python
if ! command -v python3 &>/dev/null; then
  echo "ERROR: Python 3 is not installed."
  echo "Please install Python 3.11 or later from https://www.python.org/downloads/"
  exit 1
fi

PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
echo "Python found: $PYTHON_VERSION"

# Create virtual environment
if [ ! -d "venv" ]; then
  echo ""
  echo "Creating virtual environment..."
  python3 -m venv venv
  echo "Virtual environment created."
else
  echo "Virtual environment already exists."
fi

# Activate and install dependencies
echo ""
echo "Installing dependencies..."
source venv/bin/activate
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt
echo "Dependencies installed."

# Create .env from template if it doesn't exist
if [ ! -f ".env" ]; then
  echo ""
  cp .env.example .env
  echo "Created .env configuration file."
  echo ""
  echo "----------------------------------------------"
  echo "  NEXT STEP: Edit .env with your settings"
  echo "----------------------------------------------"
  echo ""
  echo "  Open .env in a text editor and fill in:"
  echo "  1. ANTHROPIC_API_KEY  — from https://console.anthropic.com"
  echo "  2. SMTP_USERNAME      — your Gmail address"
  echo "  3. SMTP_PASSWORD      — your Gmail App Password"
  echo "  4. ALERT_RECIPIENTS   — email(s) to receive alerts"
  echo ""
else
  echo ".env already exists. Skipping."
fi

# Create data directory
mkdir -p data

echo ""
echo "============================================"
echo "  Setup complete!"
echo "============================================"
echo ""
echo "After editing .env, run:"
echo ""
echo "  source venv/bin/activate"
echo "  python monitor.py --test-email     # Verify email works"
echo "  python monitor.py                  # Run one check now"
echo "  python monitor.py --schedule       # Run on a schedule"
echo ""
