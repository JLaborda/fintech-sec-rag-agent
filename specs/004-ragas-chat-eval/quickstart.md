# Quickstart: RAGAS Evaluation of Cited 10-K Chat

Validation guide only. Do not start these runs until the spec 003 chat can answer one grounded question and the Phase-1 signal E2E is green.

## Prerequisites

- Python 3.12 and `pip install -e '.[dev]'` plus the eval extras named in `plan.md`
- Spec 003 chat reachable, with the demo key
- One indexed `V` 10-K or 10-K/A
- AWS credentials in `eu-west-1` and Bedrock access to `eu.anthropic.claude-sonnet-4-5-20250929-v1:0`
- Question set at `fixtures/eval/chat_questions.json`

## 1. Inspect the fixed set

Open `fixtures/eval/chat_questions.json`.

**Expected**: 10 items, one `V` filing, every item has an expected answer, grounded items name `expected_chunk_id`, and at least one item expects insufficient evidence.

## 2. Mocked unit checks (no live AWS)

```bash
pytest tests/unit/test_chat_eval_set.py tests/unit/test_chat_eval_judge.py tests/unit/test_chat_eval_report.py -q
```

**Expected**: incomplete sets are rejected; the judge wrapper is locked to the Sonnet EU profile and does not call an external model service; a forced judge failure marks the item `failed` with no invented score.

## 3. Live report

```bash
export RUN_CHAT_RAGAS=1
sec-signals eval-chat --questions fixtures/eval/chat_questions.json --out reports/chat-eval
```

**Expected**: `reports/chat-eval.md` and `reports/chat-eval.json` cover all 10 questions. Each scored row shows the chat reply, expected answer, cited chunk, expected chunk, and judge scores. The summary is present. Warehouse scores are absent.

## 4. Rerun stability

Run the same command again.

**Expected**: the same 10 questions, expected answers, and expected chunks are used.

## 5. Optional extras (skip unless time remains)

- Dashboard: only after step 3, and only if it shows the same rows as the report.
- Signal-emission evaluation: only after step 3, as a separate report.

## Success mapping

| Step | Spec |
|------|------|
| 1 | SC-003, US2 |
| 2 | SC-004, SC-005, US3 |
| 3–4 | SC-001, SC-002, SC-006, US1 |
| 5 | US4, US5 optional |
