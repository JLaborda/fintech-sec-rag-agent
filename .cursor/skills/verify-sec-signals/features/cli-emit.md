# Secondary CLI emit

`sec-signals emit` re-emits or backfills signals. The CLI help states this is secondary; the primary path is on-ingest Fargate.

## Sub-features

- `emit-help` documents re-emit / backfill.
- `emit-live` runs `sec-signals emit --tickers V --out <dir>` against the lake and AOSS.
- `emit-validate` writes debug JSON that `sec-signals validate` can check.

## How to get to it (user POV)

- Run `sec-signals emit --help`.
- Run `sec-signals emit --tickers V --persist-warehouse` after setting `SEC_SIGNALS_RAW_BUCKET` and `SEC_SIGNALS_AOSS_ENDPOINT`.
- The HTTP API `POST /v1/signals:batchEmit` is the other secondary path and needs SigV4 plus `DEMO_API_KEY`.

## Driving it with verify-sec-signals

Preconditions:

- Local help/validate proofs need only `launch.sh`.
- Live emit needs the AWS tier, lake objects, and AOSS read access for `grok-verify`.

- **Help.** Run `sec-signals emit --help`. Stdout mentions re-emit or backfill.
- **Local mocked.** `tests/integration/test_cli_emit.py` covers help and fixture validate without AWS.
- **Live emit.** Only after a successful primary-path proof, and only if the change is emit/backfill. Run `sec-signals emit --tickers V --no-persist-warehouse --out "$EVIDENCE/emit-out"`.
- **Proof.** `sec-signals validate --file "$EVIDENCE/emit-out/V.json"` prints `valid emission`.

## Gotchas

- Live emit exits 4 when `SEC_SIGNALS_RAW_BUCKET` or `SEC_SIGNALS_AOSS_ENDPOINT` is missing.
- `grok-verify` has AOSS read-only data access. Live `emit` that writes vectors will fail; use it only as a read/re-emit check after the Fargate worker has indexed.
- Do not treat secondary emit as a substitute for proving `demo-index-emit`.
- `grok-verify` is not granted `lambda:InvokeFunction` or API Gateway invoke; the HTTP secondary path is out of this skill's AWS drive.
