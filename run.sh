#!/usr/bin/env bash
# Launch the IDAMP Streamlit app.
#
# Usage:
#   ./run.sh
#
# Make sure you've installed dependencies first:
#   pip install -r requirements.txt
# and that .env contains a valid GROQ_API_KEY (see .env.example).

set -euo pipefail
cd "$(dirname "$0")"

if [ ! -f .env ]; then
    echo "⚠️  No .env file found. Copy .env.example to .env and add your GROQ_API_KEY first."
    exit 1
fi

streamlit run app/streamlit_app.py
