# Index and emit pipeline

The primary path indexes filing chunks into OpenSearch Serverless collection `demo-chunks` and emits hermetic signals through Fargate worker started by Step Functions `demo-index-emit`.

## Sub-features

- `pipeline-trigger` starts from a raw primary-document object under `raw/edgar/`.
- `pipeline-wait` waits until the filing execution is `SUCCEEDED`, `FAILED`, `TIMED_OUT`, or `ABORTED`.
- `pipeline-logs` checks CloudWatch `/sec-signals/demo` for a missing `signal-emission.schema.json`.
- `pipeline-chunks` reads AOSS for at least one chunk of the accession.

## How to get to it (user POV)

- Land a raw filing; EventBridge rule `demo-raw-created` starts `demo-index-emit`.
- demo-cd create waits with `scripts/demo_cd_wait_index_emit.py` after the optional `V` upload.
- Operators can inspect executions in the Step Functions console. Verifiers use the AWS CLI as `grok-verify`.

## Driving it with verify-sec-signals

Preconditions:

- Doctor confirmed `demo-index-emit` exists and `demo-chunks` is `ACTIVE`.
- This run has not already started a filing execution.

- **Start.** Upload the fixture with `drive-aws.sh`. Do not call `states:StartExecution` after the upload.
- **Wait.** `drive-aws.sh` lists executions and matches input key `raw/edgar/0001403161/verify-<stamp>/primary.txt`.
- **Timeout.** If status stays `RUNNING` past `VERIFY_TIME_BUDGET_SECONDS` (default 600), stop that execution only.
- **Local stand-in.** When AWS is unavailable, run `drive-local.sh`, which executes `tests/integration/test_ingest_index_emit.py`.
- **Proof.** Save `execution.json` with ARN, status, start, and stop. Duration goes in `execution-summary.json`. After success, `drive-aws.sh` records the AOSS chunk count in `aoss-chunk-count.json` and fails if that count is 0.

## Gotchas

- Provenance sidecar executions succeed immediately and are not proof that indexing ran.
- `scripts/demo_cd_wait_index_emit.py` waits up to 5400 seconds; this skill uses a shorter verification budget and stops the execution it started.
- `grok-verify` can `StartExecution` and `StopExecution` on `demo-index-emit` and cannot `ecs:RunTask`.
- If the demo is missing, stop and ask the human to run demo-cd create.
