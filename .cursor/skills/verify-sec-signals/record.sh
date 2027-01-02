#!/usr/bin/env bash
# Record a command with asciinema and render GIF plus a PNG screenshot.
set -euo pipefail

if [[ $# -lt 2 ]]; then
  echo "usage: record.sh EVIDENCE_DIR COMMAND [ARGS...]" >&2
  exit 2
fi

EVIDENCE_DIR="$1"
shift
mkdir -p "$EVIDENCE_DIR"

CAST="$EVIDENCE_DIR/terminal.cast"
GIF="$EVIDENCE_DIR/terminal.gif"
PNG="$EVIDENCE_DIR/terminal.png"

# --overwrite keeps a retry from appending to a previous cast.
asciinema rec --overwrite --cols 100 --rows 30 --command "$(printf '%q ' "$@")" "$CAST"
agg "$CAST" "$GIF"
frame_dir="$(mktemp -d)"
ffmpeg -y -i "$GIF" "$frame_dir/frame-%03d.png" >/dev/null
last_frame="$(ls "$frame_dir"/frame-*.png | tail -n 1)"
cp "$last_frame" "$PNG"
rm -rf "$frame_dir"
echo "recorded $CAST"
echo "rendered $GIF"
echo "screenshot $PNG"
