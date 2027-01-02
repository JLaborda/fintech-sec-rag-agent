#!/usr/bin/env bash
# Drive the real demo path: upload the smallest fixture, wait for one execution.
# Cost rules: at most one demo-index-emit execution; never terraform; never demo-cd.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EVIDENCE_DIR="${1:?usage: drive-aws.sh EVIDENCE_DIR}"
cd "$ROOT"

if [[ -f .venv/bin/activate ]]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi

mkdir -p "$EVIDENCE_DIR"
region="${AWS_DEFAULT_REGION:-${AWS_REGION:-eu-west-1}}"
bucket="demo-sec-signals-lake"
account="$(aws sts get-caller-identity --query Account --output text)"
sm_arn="arn:aws:states:${region}:${account}:stateMachine:demo-index-emit"
timeout_seconds="${VERIFY_TIME_BUDGET_SECONDS:-600}"

stamp="$(date -u +%Y%m%dT%H%M%SZ)"
cik="0001403161"
accession="verify-${stamp}"
prefix="raw/edgar/${cik}/${accession}"
started_iso="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

python - <<PY
import json
from datetime import UTC, datetime
from pathlib import Path
sidecar = {
    "ticker": "V",
    "cik": "${cik}",
    "accession_number": "${accession}",
    "form": "10-K",
    "filing_date": "2025-11-15",
    "source_urls": ["https://www.sec.gov/example-verify-fixture"],
    "primary_document": "primary.txt",
    "ingested_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
}
Path("${EVIDENCE_DIR}/provenance.json").write_text(json.dumps(sidecar, indent=2) + "\n", encoding="utf-8")
PY

# Sidecar first: SFN ignores provenance.json and runs on the primary document event.
aws s3 cp "$EVIDENCE_DIR/provenance.json" "s3://${bucket}/${prefix}/provenance.json" --region "$region"
aws s3 cp fixtures/filings/sample_10k_snippet.txt "s3://${bucket}/${prefix}/primary.txt" --region "$region"
printf '%s\n' "$prefix" >"$EVIDENCE_DIR/uploaded-prefix.txt"
printf '%s\n' "$accession" >"$EVIDENCE_DIR/accession.txt"
echo "$started_iso" >"$EVIDENCE_DIR/ingest-started.txt"

deadline=$((SECONDS + timeout_seconds))
execution_arn=""
status=""
while (( SECONDS < deadline )); do
  mapfile -t arns < <(aws stepfunctions list-executions --state-machine-arn "$sm_arn" --region "$region" \
    --max-results 20 --query 'executions[].executionArn' --output text | tr '\t' '\n')
  for arn in "${arns[@]}"; do
    [[ -z "$arn" || "$arn" == "None" ]] && continue
    detail="$(aws stepfunctions describe-execution --execution-arn "$arn" --region "$region" --output json)"
    key="$(python -c 'import json,sys; print(json.loads(json.load(sys.stdin).get("input") or "{}").get("key",""))' <<<"$detail")"
    if [[ "$key" == "${prefix}/primary.txt" ]]; then
      execution_arn="$arn"
      status="$(python -c 'import json,sys; print(json.load(sys.stdin)["status"])' <<<"$detail")"
      printf '%s\n' "$detail" >"$EVIDENCE_DIR/execution.json"
      break
    fi
  done
  if [[ "$status" == "SUCCEEDED" || "$status" == "FAILED" || "$status" == "TIMED_OUT" || "$status" == "ABORTED" ]]; then
    break
  fi
  sleep 20
done

if [[ -z "$execution_arn" ]]; then
  echo "demo-index-emit execution for ${prefix}/primary.txt was not found" >&2
  exit 1
fi

if [[ "$status" == "RUNNING" ]]; then
  echo "execution exceeded ${timeout_seconds}s; stopping $execution_arn" >&2
  aws stepfunctions stop-execution --execution-arn "$execution_arn" --region "$region" \
    | tee "$EVIDENCE_DIR/stop-execution.json"
  exit 1
fi

export VERIFY_EXECUTION_ARN="$execution_arn"
python - <<PY
import json
from datetime import datetime
from pathlib import Path
detail = json.loads(Path("${EVIDENCE_DIR}/execution.json").read_text(encoding="utf-8"))
start = datetime.fromisoformat(detail["startDate"].replace("Z", "+00:00"))
stop = datetime.fromisoformat(detail["stopDate"].replace("Z", "+00:00")) if detail.get("stopDate") else None
summary = {
    "executionArn": detail["executionArn"],
    "status": detail["status"],
    "duration_seconds": (stop - start).total_seconds() if stop else None,
}
Path("${EVIDENCE_DIR}/execution-summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
print(json.dumps(summary, indent=2))
if detail["status"] != "SUCCEEDED":
    raise SystemExit(1)
PY

echo "== collect AOSS chunk count and lake signal JSON =="
set +e
python "$SKILL_DIR/verify_evidence.py" collect-aws \
  --dir "$EVIDENCE_DIR" \
  --accession "$accession" \
  --ticker V \
  --region "$region" \
  --bucket "$bucket" \
  --collection demo-chunks \
  --execution-status "$status"
collect_rc=$?
set -e

if [[ -f "$EVIDENCE_DIR/emission.json" ]]; then
  sec-signals validate --file "$EVIDENCE_DIR/emission.json" | tee "$EVIDENCE_DIR/schema-cli.txt"
  python "$SKILL_DIR/verify_evidence.py" validate-file --file "$EVIDENCE_DIR/emission.json" \
    >"$EVIDENCE_DIR/schema-check.json"
else
  echo "emitted signal JSON was not downloaded" >&2
  collect_rc=1
fi

python - <<PY
import json
from pathlib import Path
evidence = Path("${EVIDENCE_DIR}")
chunks = json.loads((evidence / "aoss-chunk-count.json").read_text(encoding="utf-8"))
schema = json.loads((evidence / "schema-check.json").read_text(encoding="utf-8"))
verdict = json.loads((evidence / "verdict.json").read_text(encoding="utf-8"))
print(json.dumps({"chunks": chunks, "schema": schema, "verdict": verdict}, indent=2))
if int(chunks.get("chunk_count") or 0) == 0:
    raise SystemExit("AOSS chunk count for this accession is 0")
if schema.get("ok") is not True:
    raise SystemExit("emitted signal JSON failed validation")
if verdict.get("ok") is not True:
    raise SystemExit("AWS verdict is not ok")
PY
exit "$collect_rc"

