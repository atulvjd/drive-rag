#!/bin/bash
set -e
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if ! ollama list >/dev/null 2>&1; then
    echo "Start Ollama and try again."
    exit 1
fi
for model in mxbai-embed-large llama3.2:3b; do
    ollama show "$model" >/dev/null 2>&1 || ollama pull "$model"
done
if [ ! -x .venv/bin/python ]; then
    /usr/bin/python3 -m venv .venv
fi
.venv/bin/python -m pip install -q -r requirements.txt
.venv/bin/python demo.py
