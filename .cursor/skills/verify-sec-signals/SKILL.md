---
name: verify-sec-signals
description: Use whenever you have built or changed something in fintech-sec-rag-agent and must prove it works. Drives the sec-signals CLI and, when grok-verify credentials exist, the real deployed demo, then leaves recorded terminal evidence, screenshots, and AWS side-effect outputs.
---

# Verify SEC signals

This skill proves the Phase-1 SEC 10-K signal generator. The primary surface is the `sec-signals` CLI plus the live demo pipeline: S3 `raw/edgar/` → EventBridge → Step Functions `demo-index-emit` → Fargate index + emit. There is no long-running local server. Two verification runs must not share one demo execution; the lake and state machine are shared AWS resources.

Read [features/README.md](features/README.md) before driving. Drive the mapped feature that matches the change.

## Launch

From the repository root:

```bash
.cursor/skills/verify-sec-signals/launch.sh
```

Ready when the script prints `launch ready:` and `sec-signals --help` succeeds. Launch installs `pip install -e '.[dev]'` into `.venv`, puts `sec-signals` on `PATH`, and requires `asciinema`, `agg`, and `ffmpeg`.

There is no daemon to keep alive. Each drive starts in its own recorded terminal.

## Doctor

Run this first, before any drive:

```bash
.cursor/skills/verify-sec-signals/doctor.sh verification-evidence/<UTC timestamp>
```

Doctor is read-only. It checks that Python 3.12, `sec-signals`, package imports, `asciinema`, and `agg` are present.

AWS tier:

1. If `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` (or `AWS_PROFILE`) are missing, doctor prints `AWS_TIER stopped: missing AWS credentials` and `DOCTOR local ready; AWS tier UNVERIFIED`. Stop. Do not invent credentials. Do not call AWS.
2. If credentials exist, `aws sts get-caller-identity` must show IAM user `grok-verify`. Any other principal stops the AWS tier.
3. `demo-index-emit` must exist and collection `demo-chunks` must be `ACTIVE`. If either check fails, STOP and tell the human to run demo-cd create. Never deploy the demo. Never run `terraform apply`, `terraform destroy`, or `gh workflow run demo-cd.yml`.

## Drive

Create an evidence directory first:

```bash
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
EVIDENCE="verification-evidence/${STAMP}"
mkdir -p "$EVIDENCE"
```

### Local mocked path (no AWS)

Use this when doctor stopped the AWS tier, or to prove CLI/schema behavior without spending demo budget:

```bash
.cursor/skills/verify-sec-signals/record.sh "$EVIDENCE" \
  .cursor/skills/verify-sec-signals/drive-local.sh "$EVIDENCE"
```

`drive-local.sh` runs:

```bash
sec-signals validate --file fixtures/emissions/valid_ok_mix.json
pytest tests/integration/test_ingest_index_emit.py tests/integration/test_cli_emit.py -q
```

Those tests use the repo's in-memory S3, fake indexer, fake retriever, and fake extractor. They are the mocked production boundaries already in the tree.

### Real demo path (AWS)

Only after doctor reports `DOCTOR ready; AWS tier available`.

Cost rules:

- At most **one** `demo-index-emit` execution per verification run.
- Use the smallest bundled fixture filing: `fixtures/filings/sample_10k_snippet.txt`.
- Never run terraform. Never dispatch demo-cd.
- Time budget: `VERIFY_TIME_BUDGET_SECONDS` (default 600). If the execution is still `RUNNING` when the budget expires, `drive-aws.sh` calls `states:StopExecution` on **that** execution only.

The real user path for a cheap proof is not `sec-signals ingest --tickers V` (that downloads a full EDGAR 10-K). Upload the fixture the same way `write_raw_filing` does: provenance sidecar first, then the primary document under `raw/edgar/`. EventBridge starts `demo-index-emit`.

```bash
.cursor/skills/verify-sec-signals/record.sh "$EVIDENCE" \
  .cursor/skills/verify-sec-signals/drive-aws.sh "$EVIDENCE"
```

Do **not** also call `states:StartExecution` after the upload: that would be a second execution.

After `SUCCEEDED`, `drive-aws.sh` collects read-only side effects: AOSS chunk count for this run's accession (SigV4 search on `sec-10k-chunks`) and the debug signal JSON under `signals/0.1.0/V/<accession>/`. It writes `aoss-chunk-count.json`, `emission.json`, `schema-check.json`, and `verdict.json`, runs `sec-signals validate` on the downloaded JSON, and fails when the chunk count is 0 or validation fails.

Optional later CLI checks, still as `grok-verify`:

```bash
export AWS_REGION=eu-west-1
export SEC_SIGNALS_RAW_BUCKET=demo-sec-signals-lake
# AOSS endpoint comes from the live collection; doctor already required demo-chunks ACTIVE.
sec-signals validate --file fixtures/emissions/valid_ok_mix.json
```

`sec-signals ingest --tickers V` needs `SEC_EDGAR_USER_AGENT` and hits EDGAR. Use it only when the change is specifically ingest-from-EDGAR, and still keep the one-execution budget.

## Evidence

Proof standards:

- Exercise the real user path, not a private setter.
- Capture the action and the resulting state.
- Verify side effects: schema-valid emission, execution ARN/status/duration, AOSS chunk count, lake objects.
- Mocks only where the repo already isolates EDGAR, Bedrock, or AOSS (`tests/integration/`).

Record the terminal, render a GIF, and take a screenshot with `record.sh`. Save raw outputs in `verification-evidence/<UTC timestamp>/` (gitignored). Then copy them to the cloud-agent artifacts directory:

```bash
.cursor/skills/verify-sec-signals/collect-evidence.sh "$EVIDENCE"
```

Required files: `terminal.cast`, `terminal.gif`, `terminal.png`, `doctor.txt`, `verdict.json`. AWS runs also keep `sts-get-caller-identity.json`, `execution.json`, `execution-summary.json`, `aoss-chunk-count.json`, `emission.json`, and schema-check output for the downloaded emission JSON.

Every PR this agent opens gets an `## Evidence` section with links to those artifacts and a one-line verdict per acceptance criterion.

If the AWS tier did not run, mark it **UNVERIFIED** and list what the first real run must confirm:

- `aws sts get-caller-identity` returns `grok-verify`
- `demo-index-emit` exists and `demo-chunks` is `ACTIVE`
- fixture upload under `raw/edgar/` starts exactly one filing execution
- execution reaches `SUCCEEDED` within the time budget
- CloudWatch `/sec-signals/demo` has no `FileNotFoundError` for `signal-emission.schema.json`
- AOSS returns at least one chunk for the accession
- curated or debug signal JSON validates against `src/sec_signals/schemas/signal-emission.schema.json`

## Cleanup

```bash
.cursor/skills/verify-sec-signals/cleanup.sh "$EVIDENCE"
```

Stop only processes this run started (PIDs recorded in `started.pid`) and only this run's Step Functions execution if it is still running. Never kill by process name. Never delete evidence. Never delete AWS data other than objects this run uploaded, and only if the `grok-verify` policy allows it. The current policy grants `s3:PutObject` on `raw/edgar/*` and does **not** grant `s3:DeleteObject`, so leave uploaded fixture objects in the lake.

## Helpers

All helpers are executable and live in this directory:

| Script | Purpose |
|--------|---------|
| `launch.sh` | Install deps and confirm the CLI is ready |
| `doctor.sh` | Read-only local + AWS readiness |
| `record.sh` | asciinema record, `agg` GIF, ffmpeg PNG |
| `drive-local.sh` | CLI validate + mocked integration tests |
| `drive-aws.sh` | One fixture upload, one `demo-index-emit` wait, then AOSS/lake collection |
| `collect-evidence.sh` | Summarize and copy evidence to `/opt/cursor/artifacts` |
| `cleanup.sh` | Stop this run's processes; keep evidence |
| `verify_evidence.py` | Schema check, AWS-tier gating, evidence summary |
