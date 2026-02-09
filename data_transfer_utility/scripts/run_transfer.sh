#!/bin/bash
set -e

# Determine the project root directory
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"
PROJECT_ROOT="$SCRIPT_DIR/.."

# Move to project root
cd "$PROJECT_ROOT"

# Configuration
VENV_DIR="venv"
REQUIREMENTS="requirements.txt"
MAIN_SCRIPT="src/main.py"

# Check for Python 3
if ! command -v python3 &> /dev/null; then
    echo "Error: python3 is required but not installed."
    exit 1
fi

# Create virtual environment if it doesn't exist
if [ ! -d "$VENV_DIR" ]; then
    echo "Creating virtual environment in $VENV_DIR..."
    python3 -m venv "$VENV_DIR"
fi

# Activate virtual environment
source "$VENV_DIR/bin/activate"

# Install dependencies if requirements.txt has changed or first run
# Simple check: always try to install (pip is fast if cached)
echo "Ensuring dependencies are installed..."
pip install -r "$REQUIREMENTS" -q

# Execute the utility
echo "Starting Data Transfer Utility..."
python "$MAIN_SCRIPT" "$@"

EXIT_CODE=$?

if [ $EXIT_CODE -eq 0 ]; then
    echo "Job completed successfully."
else
    echo "Job failed with exit code $EXIT_CODE. Check logs for details."
fi

exit $EXIT_CODE
