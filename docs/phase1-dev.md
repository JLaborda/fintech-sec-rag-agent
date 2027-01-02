# Phase-1 developer notes

See Spec Kit quickstart: [`specs/001-10k-signal-demo/quickstart.md`](../specs/001-10k-signal-demo/quickstart.md).

## Locked stack

| Concern | Value |
|---------|-------|
| Region | `eu-west-1` |
| LLM | `eu.anthropic.claude-haiku-4-5-20251001-v1:0` (Bedrock Converse) |
| Embeddings | Local `BAAI/bge-small-en-v1.5` @ 384-d (default). Set `SEC_SIGNALS_EMBEDDINGS=titan` for Titan V2 @ 1024-d. |
| Vector (RAG only) | OpenSearch Serverless |
| Durable signals | S3 curated Parquet + Glue + Athena |
| Primary path | S3 raw → Step Functions → Fargate (index + emit + warehouse) |
| Secondary | CLI / API Gateway Lambda re-emit / backfill |

## Local setup

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
# Worker/Lambda images install the local embedding extra:
# pip install -e '.[local-embed]'
pytest tests/contract tests/unit -q
```

## Live AWS (optional)

See [`phase1-e2e-aws.md`](phase1-e2e-aws.md). Required env for CLI / Fargate:

- `SEC_SIGNALS_RAW_BUCKET`
- `SEC_SIGNALS_AOSS_ENDPOINT`
- `SEC_EDGAR_USER_AGENT` (ingest)
- Bedrock access for Haiku 4.5 in `eu-west-1` (Titan V2 only if `SEC_SIGNALS_EMBEDDINGS=titan`)
- Worker image bakes the local embedding model; do not download it at task start
