# CLI contract: `sec-signals eval-chat`

Operator command for the required chat evaluation report.

## Command

```text
sec-signals eval-chat --questions fixtures/eval/chat_questions.json --out reports/chat-eval
```

| Option | Rule |
|--------|------|
| `--questions` | Path to the fixed question set. Default `fixtures/eval/chat_questions.json` |
| `--out` | Output prefix. Writes `<prefix>.md` and `<prefix>.json` |
| `--chat-base-url` | Chat HTTP base URL from spec 003. Required for a live run |
| demo key | Read from the existing demo-key setting. Missing key fails the run |

## Behavior

1. Refuse to start if the chat adapter cannot be reached, or if the question set fails the data-model rules.
2. Ask the cited chat each question for that item’s ticker and filing.
3. Score replies with RAGAS using the Bedrock Sonnet judge only.
4. Write the report even when some items fail. Failed items are marked `failed`.
5. Exit `0` when the report covers all 10 questions. Exit non-zero when the run cannot start.

## Report contract

Markdown and JSON MUST contain the same per-question fields:

- `question_id`, `question`
- chat `answer_text`, `source_chunk_id`, `source_chunk_text`
- `expected_answer`, `expected_chunk_id`, `expected_chunk_text`
- `faithfulness`, `factual_correctness`, `context_recall`, `chunk_match`
- `status` (`scored` or `failed`)

JSON MUST also include `summary` and `judge_model_id`.

The report MUST NOT include warehouse signal scores. Framing MUST say research / decision support, not investment advice.

## Out of this command

- No dashboard.
- No signal-emission evaluation.
- No change to chat, emit, or warehouse commands.
