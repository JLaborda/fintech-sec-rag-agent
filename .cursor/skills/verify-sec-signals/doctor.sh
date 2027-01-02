#!/usr/bin/env bash
# Read-only readiness check. Run before any drive step.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EVIDENCE_DIR="${1:-}"
cd "$ROOT"

if [[ -f .venv/bin/activate ]]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi

report() {
  echo "$1"
  if [[ -n "$EVIDENCE_DIR" ]]; then
    mkdir -p "$EVIDENCE_DIR"
    printf '%s\n' "$1" >>"$EVIDENCE_DIR/doctor.txt"
  fi
}

if [[ -n "$EVIDENCE_DIR" ]]; then
  mkdir -p "$EVIDENCE_DIR"
  : >"$EVIDENCE_DIR/doctor.txt"
fi

fail=0
if ! command -v python3.12 >/dev/null; then
  report "FAIL python3.12 is not installed"
  fail=1
else
  report "OK python3.12 $(python3.12 --version 2>&1)"
fi

if ! command -v sec-signals >/dev/null; then
  report "FAIL sec-signals is not on PATH; run launch.sh"
  fail=1
else
  report "OK sec-signals $(command -v sec-signals)"
fi

if ! python -c "import sec_signals, pytest, boto3" >/dev/null 2>&1; then
  report "FAIL Python deps missing; run launch.sh"
  fail=1
else
  report "OK Python package imports"
fi

if ! command -v asciinema >/dev/null || ! command -v agg >/dev/null; then
  report "FAIL asciinema and agg are required for terminal evidence"
  fail=1
else
  report "OK asciinema and agg"
fi

identity_arn=""
if [[ -z "${AWS_ACCESS_KEY_ID:-}" || -z "${AWS_SECRET_ACCESS_KEY:-}" ]] && [[ -z "${AWS_PROFILE:-}" ]]; then
  report "AWS_TIER stopped: missing AWS credentials"
  python "$SKILL_DIR/verify_evidence.py" aws-tier --identity-arn "" || true
  if [[ -n "$EVIDENCE_DIR" ]]; then
    python "$SKILL_DIR/verify_evidence.py" aws-tier --identity-arn "" >"$EVIDENCE_DIR/aws-tier.json" || true
  fi
  if [[ "$fail" -ne 0 ]]; then
    report "DOCTOR local checks failed"
    exit 1
  fi
  report "DOCTOR local ready; AWS tier UNVERIFIED"
  exit 0
fi

if ! command -v aws >/dev/null; then
  report "AWS_TIER stopped: aws CLI is not installed"
  exit 1
fi

identity_json="$(aws sts get-caller-identity --output json)"
identity_arn="$(python -c 'import json,sys; print(json.load(sys.stdin)["Arn"])' <<<"$identity_json")"
report "STS identity: $identity_arn"
if [[ -n "$EVIDENCE_DIR" ]]; then
  printf '%s\n' "$identity_json" >"$EVIDENCE_DIR/sts-get-caller-identity.json"
fi

set +e
python "$SKILL_DIR/verify_evidence.py" aws-tier --identity-arn "$identity_arn"
tier_rc=$?
set -e
if [[ -n "$EVIDENCE_DIR" ]]; then
  python "$SKILL_DIR/verify_evidence.py" aws-tier --identity-arn "$identity_arn" \
    >"$EVIDENCE_DIR/aws-tier.json" || true
fi
if [[ "$tier_rc" -ne 0 ]]; then
  report "AWS_TIER stopped: caller is not grok-verify"
  exit 1
fi

region="${AWS_DEFAULT_REGION:-${AWS_REGION:-eu-west-1}}"
account="$(python -c 'import json,sys; print(json.load(sys.stdin)["Account"])' <<<"$identity_json")"
sm_arn="arn:aws:states:${region}:${account}:stateMachine:demo-index-emit"
if ! aws stepfunctions describe-state-machine --state-machine-arn "$sm_arn" --region "$region" \
  >"${EVIDENCE_DIR:-/tmp}/state-machine.json" 2>"${EVIDENCE_DIR:-/tmp}/state-machine.err"; then
  report "STOP demo is not deployed: state machine demo-index-emit is missing."
  report "Ask the human to run demo-cd create. Never deploy it from this skill."
  exit 1
fi
report "OK state machine demo-index-emit exists"

collection_status="$(aws opensearchserverless batch-get-collection --names demo-chunks --region "$region" \
  --query 'collectionDetails[0].status' --output text)"
if [[ -n "$EVIDENCE_DIR" ]]; then
  aws opensearchserverless batch-get-collection --names demo-chunks --region "$region" \
    --output json >"$EVIDENCE_DIR/aoss-demo-chunks.json"
fi
if [[ "$collection_status" != "ACTIVE" ]]; then
  report "STOP demo is not deployed: collection demo-chunks status is ${collection_status:-missing}."
  report "Ask the human to run demo-cd create. Never deploy it from this skill."
  exit 1
fi
report "OK collection demo-chunks is ACTIVE"

if [[ "$fail" -ne 0 ]]; then
  report "DOCTOR local checks failed"
  exit 1
fi
report "DOCTOR ready; AWS tier available"
exit 0
