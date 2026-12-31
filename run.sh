#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
SLUG="${1:-orinoco-lago-maracaibo}"
SCRIPT="${2:-scripts/orinoco_maracaibo_script.json}"
REFS="${3:-https://www.youtube.com/watch?v=AKehU1_amE8,https://www.youtube.com/watch?v=FmfvPk8mBkg,https://www.youtube.com/watch?v=lykQqBb253A,https://www.youtube.com/watch?v=2BABZ6kVXu4}"
TTS="${4:-edge}"
PYTHONPATH=src .venv/bin/python -m factory run --slug "$SLUG" --refs "$REFS" --script-file "$SCRIPT" --tts-engine "$TTS"
