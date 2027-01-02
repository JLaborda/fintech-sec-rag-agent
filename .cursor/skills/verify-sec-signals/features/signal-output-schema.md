# Signal output and schema

A successful emit produces a hermetic JSON emission with five closed-catalog factors, citations on scored claims, and a research-not-advice disclaimer. The packaged schema is `src/sec_signals/schemas/signal-emission.schema.json`.

## Sub-features

- `schema-validate` accepts `fixtures/emissions/valid_ok_mix.json`.
- `schema-reject` fails closed when the disclaimer is missing or a scored claim has no citation.
- `schema-cli` prints `valid emission for V accession=...` from `sec-signals validate`.

## How to get to it (user POV)

- Run `sec-signals validate --file fixtures/emissions/valid_ok_mix.json`.
- After a live emit, download debug JSON from `s3://demo-sec-signals-lake/signals/0.1.0/<ticker>/<accession>/0.1.0.json` or inspect curated Parquet under `curated/signals/`.
- Contract tests live in `tests/contract/test_signal_emission_schema.py`.

## Driving it with verify-sec-signals

Preconditions:

- `launch.sh` is ready.
- For local proof, AWS is not required.

- **Validate fixture.** Run `sec-signals validate --file fixtures/emissions/valid_ok_mix.json`. Exit code 0 and stdout contains `valid emission for V`.
- **Helper check.** Run `python .cursor/skills/verify-sec-signals/verify_evidence.py validate-file --file fixtures/emissions/valid_ok_mix.json`. JSON field `ok` is true and `factor_count` is 5.
- **Live emission.** After an AWS pipeline success, `drive-aws.sh` downloads the debug JSON and runs `sec-signals validate` on it. Validation failure fails the drive.
- **Proof.** Keep `schema-check.json` and the terminal recording of the validate command.

## Gotchas

- Uncited `ok` factors are dropped to `insufficient_evidence` before schema validation.
- `insufficient_evidence` factors must not carry polarity, conviction, or citation.
- Durable signals also land as curated Parquet; OpenSearch is RAG-only and is not the system of record.
