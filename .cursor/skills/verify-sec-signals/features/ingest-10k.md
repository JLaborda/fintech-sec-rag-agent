# Ingest a 10-K

Ingest lands a 10-K or 10-K/A in the raw lake so the primary S3 → Step Functions → Fargate path can start.

## Sub-features

- `ingest-cli` fetches the latest demo-ticker 10-K through `sec-signals ingest --tickers V`.
- `ingest-fixture` uploads `fixtures/filings/sample_10k_snippet.txt` under `raw/edgar/` for a cheap verification run.
- `ingest-sidecar` writes `provenance.json` before the primary document so the state machine ignores the sidecar event.

## How to get to it (user POV)

- Run `sec-signals ingest --tickers V` after setting `SEC_SIGNALS_RAW_BUCKET` and `SEC_EDGAR_USER_AGENT`.
- demo-cd create uploads the latest `V` 10-K only when `raw/edgar/` is empty.
- A verifier uploads the bundled fixture with the same key layout `write_raw_filing` uses.

## Driving it with verify-sec-signals

Preconditions:

- `launch.sh` has printed `launch ready:`.
- `doctor.sh` has been run.
- For the AWS fixture path, doctor reported `DOCTOR ready; AWS tier available`.

- **Local stand-in.** Drive the mocked ingest/index/emit integration. Run `.cursor/skills/verify-sec-signals/drive-local.sh "$EVIDENCE"`. Pytest reports the ingest/index/emit tests passed.
- **Fixture upload.** Put the sidecar, then the snippet. Run `.cursor/skills/verify-sec-signals/drive-aws.sh "$EVIDENCE"`. The lake lists `raw/edgar/0001403161/verify-<stamp>/primary.txt`.
- **Full EDGAR ingest.** Only when the change is ingest itself. Run `sec-signals ingest --tickers V`. Stdout contains `ingested V accession=` and an `s3://demo-sec-signals-lake/raw/edgar/` URI.
- **Proof.** Keep the uploaded key, `aws s3 ls` output, and the terminal recording.

## Gotchas

- `sec-signals ingest` exits 4 when `SEC_EDGAR_USER_AGENT` or `SEC_SIGNALS_RAW_BUCKET` is missing.
- A full `V` 10-K is much larger than `sample_10k_snippet.txt` and costs more Bedrock tokens. Verification uses the snippet unless the change is EDGAR ingest.
- Uploading `provenance.json` starts a `demo-index-emit` execution that succeeds without running the worker. Count only the primary-document execution toward the one-execution budget.
- Raw objects are immutable. Reusing an accession with different bytes fails.
