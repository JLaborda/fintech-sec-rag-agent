# SEC signals verification map

This directory is the maintained source for verifying user-facing behavior of the Phase-1 SEC 10-K signal generator. Read this index before driving, then use the matching feature file.

## Baseline preconditions

- Launch with `.cursor/skills/verify-sec-signals/launch.sh`. Ready when it prints `launch ready:`.
- Run `.cursor/skills/verify-sec-signals/doctor.sh` before any drive.
- Local proofs write to `verification-evidence/<UTC timestamp>/`.
- AWS proofs require IAM user `grok-verify`, state machine `demo-index-emit`, and collection `demo-chunks` `ACTIVE`.
- Never deploy or destroy the demo from this skill.
- The demo lake and state machine are shared. Do not start a second `demo-index-emit` execution in the same verification run.

## Driving conventions

- Prefer the CLI and the documented lake upload path over private Python helpers.
- Record every drive with `record.sh`.
- Keep fixture paths literal: `fixtures/emissions/valid_ok_mix.json` and `fixtures/filings/sample_10k_snippet.txt`.
- After cleanup, confirm the evidence directory still exists.

## Proof and skip reporting

- Capture the command, stdout, stderr, and exit code.
- A schema `valid` line is not enough: keep the JSON and the validator output.
- An AWS success needs the execution ARN, terminal status, duration, and a side-effect read (AOSS chunks or lake objects).
- If doctor stops the AWS tier, mark AWS criteria **UNVERIFIED**. Do not report them as passed through the local mocked path.

## Feature entry contract

Each feature file starts with an H1 title and one paragraph. It then uses exactly four H2 sections in this order: `Sub-features`, `How to get to it (user POV)`, `Driving it with <harness>`, and `Gotchas`.

## Features

- [Ingest a 10-K](./ingest-10k.md) covers landing a raw filing that starts the primary pipeline.
- [Index and emit pipeline](./index-emit-pipeline.md) covers `demo-index-emit` and the Fargate worker.
- [Signal output and schema](./signal-output-schema.md) covers CLI validate and the emission contract.
- [Secondary CLI emit](./cli-emit.md) covers re-emit / backfill, which is not the primary path.
