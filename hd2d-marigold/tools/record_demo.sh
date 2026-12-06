#!/usr/bin/env bash
# Records the scripted demo playthrough with Godot's Movie Maker and encodes an mp4.
#   tools/record_demo.sh [out.mp4] [width] [height] [fps]
# On a machine without a GPU, run it under xvfb-run with Mesa's lavapipe Vulkan driver.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${1:-$ROOT/docs/demo.mp4}"
W="${2:-1280}"; H="${3:-720}"; FPS="${4:-30}"
TMP="$(mktemp -d)"
godot --path "$ROOT/game" --resolution "${W}x${H}" --write-movie "$TMP/demo.avi" --fixed-fps "$FPS" -- --demo
mkdir -p "$(dirname "$OUT")"
ffmpeg -y -loglevel error -i "$TMP/demo.avi" -c:v libx264 -pix_fmt yuv420p -crf 20 -preset slow \
  -c:a aac -b:a 160k -movflags +faststart "$OUT"
rm -rf "$TMP"
echo "wrote $OUT"
