# Data Model: RAGAS Evaluation of Cited 10-K Chat

File-backed demo data. No new warehouse table.

## EvaluationQuestion

| Field | Rule |
|-------|------|
| `question_id` | Required, unique in the set, non-empty |
| `ticker` | Required, one of `V`, `MA`, `PYPL`, `XYZ`, `COIN`. Locked set uses `V` |
| `accession_number` | Required, the one selected filing |
| `form` | Required, `10-K` or `10-K/A` |
| `question` | Required, non-empty |
| `expected_answer` | Required, non-empty |
| `expected_status` | Required, `ok` or `insufficient_evidence` |
| `expected_chunk_id` | Required when `expected_status` is `ok`; MUST be null when `expected_status` is `insufficient_evidence` |
| `expected_chunk_text` | Required when `expected_status` is `ok`; MUST be empty when evidence is insufficient |

## EvaluationSet

| Field | Rule |
|-------|------|
| `set_id` | Required |
| `questions` | Exactly 10 items |
| filings | All items share one `ticker` + `accession_number` |
| refusal coverage | At least one item has `expected_status` `insufficient_evidence` |

Loader MUST refuse to start if the set is empty, count is not 10, filings are mixed, or any item lacks `expected_answer` or the chunk rule above.

## ChatReplyUnderTest

| Field | Rule |
|-------|------|
| `answer_text` | Chat answer, or the insufficient-evidence statement |
| `citations` | List of filing pointers shown by the chat |
| `source_chunk_id` | Chunk id shown by the chat; null on refusal |
| `source_chunk_text` | Chunk text shown by the chat; empty on refusal |
| `retrieved_contexts` | Texts passed to RAGAS as retrieved contexts |

## JudgeScore

| Field | Rule |
|-------|------|
| `faithfulness` | RAGAS score in `[0, 1]`, or absent when the item failed |
| `factual_correctness` | RAGAS score in `[0, 1]`, or absent when the item failed |
| `context_recall` | RAGAS score in `[0, 1]`, or absent when the item failed |
| `chunk_match` | `true` only when cited `chunk_id` equals `expected_chunk_id`; refusal items match only when both sides have no chunk |
| `judge_model_id` | MUST be `eu.anthropic.claude-sonnet-4-5-20250929-v1:0` |

## EvaluationReport

| Field | Rule |
|-------|------|
| `rows` | One row per question: question, chat reply, expected answer, cited chunk, expected chunk, scores, `status` |
| `status` | `scored` or `failed` |
| `summary` | Question count, scored count, failed count, mean of each RAGAS metric over scored rows, chunk-match rate |
| framing | Research / decision support, not investment advice |

Failed rows MUST NOT contain invented answers, citations, or scores.

## EvaluationDashboard (optional)

Reads one `EvaluationReport` JSON. Shows the same rows and summary. Not required for acceptance.
