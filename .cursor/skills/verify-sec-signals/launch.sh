#!/usr/bin/env bash
# Install the sec-signals CLI and confirm it is ready for verification.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
cd "$ROOT"

if [[ ! -d .venv ]]; then
  python3.12 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install -q -e '.[dev]'

if ! command -v asciinema >/dev/null; then
  python -m pip install -q asciinema
fi
if ! command -v agg >/dev/null; then
  echo "agg is required to render terminal recordings to GIF" >&2
  exit 1
fi
if ! command -v ffmpeg >/dev/null; then
  echo "ffmpeg is required to capture a terminal screenshot from the GIF" >&2
  exit 1
fi

sec-signals --help >/dev/null
python -c "from sec_signals.cli.main import app; print('sec-signals CLI import ok')"
echo "launch ready: $(command -v sec-signals)"
