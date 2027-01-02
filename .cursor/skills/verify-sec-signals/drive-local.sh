#!/usr/bin/env bash
# Drive one local feature with the repo's mocked boundaries. No AWS calls.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EVIDENCE_DIR="${1:?usage: drive-local.sh EVIDENCE_DIR}"
cd "$ROOT"

if [[ -f .venv/bin/activate ]]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi

mkdir -p "$EVIDENCE_DIR"
echo "== local schema validation =="
sec-signals validate --file fixtures/emissions/valid_ok_mix.json
python "$SKILL_DIR/verify_evidence.py" validate-file --file fixtures/emissions/valid_ok_mix.json \
  | tee "$EVIDENCE_DIR/schema-check.json"

echo "== mocked ingest -> index -> emit =="
pytest tests/integration/test_ingest_index_emit.py tests/integration/test_cli_emit.py -q \
  | tee "$EVIDENCE_DIR/local-mocked-drive.txt"

python - <<'PY' "$EVIDENCE_DIR"
import json
import sys
from pathlib import Path

evidence = Path(sys.argv[1])
schema = json.loads((evidence / "schema-check.json").read_text(encoding="utf-8"))
verdict = {
    "tier": "local-mocked",
    "aws_tier": "UNVERIFIED",
    "schema_ok": schema.get("ok") is True,
    "feature": "signal-output-schema",
    "notes": "Drove CLI validate and mocked ingest/index/emit. AWS demo path was not run.",
}
(evidence / "verdict.json").write_text(json.dumps(verdict, indent=2) + "\n", encoding="utf-8")
print(json.dumps(verdict, indent=2))
if not verdict["schema_ok"]:
    raise SystemExit(1)
PY
