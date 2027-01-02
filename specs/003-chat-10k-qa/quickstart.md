# Quickstart: Cited 10-K Chat

**Feature**: `003-chat-10k-qa`

Validation guide only. Implementation details live in [plan.md](./plan.md) and [tasks.md](./tasks.md).

## Prerequisites

- Signal E2E is green: one demo 10-K indexed, retrieve + validated emit succeeded, `demo-index-emit` reached SUCCEEDED.
- Demo key available. Do not commit it.
- For automated checks: Python 3.12 and `pip install -e '.[dev]'` after chat dependencies land.

Do not run the live chat path before the E2E gate.

## Automated checks (no live AWS)

```bash
pytest tests/unit/test_chat_retrieve.py tests/unit/test_chat_answer.py tests/contract/test_chat_api.py -q
```

Expected:

- Retrieval calls are limited to the requested ticker and accession.
- A grounded reply includes answer, citation, and source chunk from [data-model.md](./data-model.md).
- A question with no supporting chunk returns `insufficient_evidence` and an empty `citations` list.
- Missing `x-api-key` returns 401. See [contracts/chat.openapi.yaml](./contracts/chat.openapi.yaml).

## Local demo (after implementation, still after the E2E gate)

```bash
# DEMO_API_KEY and AOSS/Bedrock env must already point at the green demo stack
uvicorn sec_signals.chat.app:app --host 127.0.0.1 --port 8080
```

1. Open the chat UI, enter the demo key, select ticker `V` and one indexed V accession.
2. Ask a question answered by that filing. Expect answer, citation, and source chunk.
3. Ask a warehouse-score question. Expect insufficient evidence, no signal score.
4. Ask a follow-up in the same tab. Expect the same filing scope.
5. Close the tab, reopen, confirm prior turns are gone.
6. Call `POST /v1/chat` without the key. Expect 401.

## AWS demo

After Terraform apply of the chat Fargate service, repeat the local demo steps against the chat URL. Confirm the disclaimer is visible. RAGAS is not part of this quickstart.
