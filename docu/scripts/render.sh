#!/usr/bin/env bash
# Render the approved V3 episode at 9:16 and 4:5.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p out
COMMON=(--codec=h264 --pixel-format=yuv420p --crf=18 --audio-codec=aac --audio-bitrate=192k --sample-rate=48000 --enforce-audio-track)
npx remotion render OrinocoMaracaiboV3 out/orinoco-maracaibo-v3-9x16.mp4 "${COMMON[@]}"
npx remotion render OrinocoMaracaiboV3Feed4x5 out/orinoco-maracaibo-v3-4x5.mp4 "${COMMON[@]}"
# Remotion writes AAC; force 48 kHz and faststart for delivery.
for f in out/orinoco-maracaibo-v3-9x16.mp4 out/orinoco-maracaibo-v3-4x5.mp4; do
  tmp="${f%.mp4}.faststart.mp4"
  ffmpeg -y -i "$f" -c:v copy -c:a aac -ar 48000 -b:a 192k -movflags +faststart "$tmp"
  mv "$tmp" "$f"
done
echo "RENDER_OK"
