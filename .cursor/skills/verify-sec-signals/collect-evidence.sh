#!/usr/bin/env bash
# Copy a finished evidence directory into the cloud-agent artifacts folder.
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "usage: collect-evidence.sh EVIDENCE_DIR" >&2
  exit 2
fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EVIDENCE_DIR="$1"
ARTIFACTS_DIR="${CURSOR_ARTIFACTS_DIR:-/opt/cursor/artifacts}"

if [[ -f "$ROOT/.venv/bin/activate" ]]; then
  # shellcheck disable=SC1091
  source "$ROOT/.venv/bin/activate"
fi

python "$SKILL_DIR/verify_evidence.py" summarize --dir "$EVIDENCE_DIR"
mkdir -p "$ARTIFACTS_DIR"
stamp="$(basename "$EVIDENCE_DIR")"
dest="$ARTIFACTS_DIR/verify-sec-signals-$stamp"
mkdir -p "$dest"
cp -R "$EVIDENCE_DIR"/. "$dest"/
echo "copied evidence to $dest"
