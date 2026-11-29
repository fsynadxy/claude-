#!/bin/bash
# Render the whole film in parallel chunks, then mux with the soundtrack.
# usage: tools/render_all.sh [jobs]
set -e
cd "$(dirname "$0")/.."
JOBS=${1:-3}
TOTAL=3996          # 133.2 s @ 30 fps
CHUNK=444
mkdir -p render/chunks
seq 0 $CHUNK $((TOTAL-1)) | xargs -P "$JOBS" -I{} sh -c '
  s={}; e=$((s+'$CHUNK')); [ $e -gt '$TOTAL' ] && e='$TOTAL'
  out=render/chunks/c$(printf %05d $s).mp4
  [ -f "$out.done" ] && exit 0
  node tools/render.js video "$out" $s $e > render/chunks/log_$s.txt 2>&1 && touch "$out.done"'
ls render/chunks/c*.mp4 | sort | sed "s/^/file '/;s/$/'/;s/render\/chunks\///" > render/chunks/list.txt
ffmpeg -y -loglevel error -f concat -safe 0 -i render/chunks/list.txt \
  -i assets/src/balcony_afternoon_instrumental.mp3 \
  -map 0:v -map 1:a -c:v libx264 -preset slow -crf 20 -pix_fmt yuv420p -tune animation \
  -c:a aac -b:a 256k -movflags +faststart -shortest render/balcony_afternoon.mp4
ffprobe -v error -show_entries format=duration,size -of default=nw=1 render/balcony_afternoon.mp4
