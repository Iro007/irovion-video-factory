#!/usr/bin/env bash
# Full documentary pipeline for the Orinoco / Maracaibo V3 reference episode.
set -euo pipefail
cd "$(dirname "$0")"
if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi
python3 scripts/gen_voice_and_music.py
python3 scripts/build_satellite_maps.py
python3 scripts/prep_media.py
python3 scripts/mix_v3.py
./scripts/render.sh
python3 scripts/verify.py
