#!/usr/bin/env bash
# Stop only processes this verification run started. Never delete evidence.
set -euo pipefail

EVIDENCE_DIR="${1:-}"
PID_FILE=""
if [[ -n "$EVIDENCE_DIR" && -f "$EVIDENCE_DIR/started.pid" ]]; then
  PID_FILE="$EVIDENCE_DIR/started.pid"
fi

if [[ -n "$PID_FILE" ]]; then
  pid="$(cat "$PID_FILE")"
  if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
    kill "$pid"
    echo "stopped pid $pid"
  fi
  rm -f "$PID_FILE"
fi

if [[ -n "${VERIFY_EXECUTION_ARN:-}" ]]; then
  echo "If execution $VERIFY_EXECUTION_ARN is still RUNNING, stop only that execution:"
  echo "aws stepfunctions stop-execution --execution-arn \"$VERIFY_EXECUTION_ARN\""
fi

echo "cleanup complete; evidence retained"
if [[ -n "$EVIDENCE_DIR" ]]; then
  ls -la "$EVIDENCE_DIR"
fi
