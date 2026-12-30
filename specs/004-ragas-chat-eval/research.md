# Research: RAGAS Evaluation of Cited 10-K Chat

Short path. Decisions below close the plan. No open clarifications.

## 1. Evaluation library and metrics

**Decision**: Use the `ragas` library. Score each chat reply with `Faithfulness`, `FactualCorrectness`, and `LLMContextRecall`. Also record a deterministic `chunk_match`.

**Rationale**: The closed decision names RAGAS. Those three metrics cover grounding, expected-answer agreement, and whether retrieval brought back the needed evidence. Chunk identity is required by the spec and is not a RAGAS metric, so the report adds `chunk_match` beside the RAGAS scores.

**Alternatives considered**: Hand-rolled judge prompts only — rejected because the decision locks RAGAS. Default RAGAS metric bundle — rejected because it can pull embedding metrics and an external default model.

## 2. Judge model path

**Decision**: Judge with `ChatBedrockConverse` on `eu.anthropic.claude-sonnet-4-5-20250929-v1:0` in `eu-west-1`, wrapped by `LangchainLLMWrapper`, and passed explicitly to `ragas.evaluate`. Temperature `0`.

**Rationale**: Spec locks Bedrock Sonnet and forbids an external model service. RAGAS defaults to an external judge if `llm` is omitted, so the run must pass the Bedrock wrapper. EU geo profile matches the existing `eu-west-1` demo. Current IAM Bedrock actions already use `Resource = ["*"]`, so this feature needs no Terraform change. The account still needs Bedrock model access for that Sonnet profile.

**Alternatives considered**: Haiku judge — cheaper, but the decision locks Sonnet. Direct `boto3` Converse without RAGAS — rejected because scoring must stay on RAGAS. OpenAI or other hosted judges — forbidden.

## 3. Chat under test

**Decision**: Call the cited 10-K chat from `specs/003-chat-10k-qa` through one adapter. Do not change chat behavior, prompts, UI, or API. Record answer text, citations, source chunk id, and source chunk text.

**Rationale**: This feature evaluates the chat. Spec 003 is not implemented on this branch yet, so the adapter is the seam. Warehouse emit is never called.

**Alternatives considered**: Re-implement retrieval inside the eval runner — rejected because that would score a second pipeline, not the chat.

## 4. Question set

**Decision**: Lock **10** questions on **one** already-indexed demo filing: ticker `V`, form `10-K` or `10-K/A`. Store them in `fixtures/eval/chat_questions.json`. At least one item expects `insufficient_evidence` and a null `expected_chunk_id`.

**Rationale**: Spec allows about 10 questions on 1 or 2 filings. One filing and exactly 10 items keep the interview run small. `V` is already in the demo universe and has a golden fixture today.

**Alternatives considered**: Two filings — allowed by the spec, deferred to save Sonnet cost. A live unfixed question list — rejected because reruns must reuse the same set.

## 5. Deliverable and optional extras

**Decision**: First deliverable is a Markdown report plus a JSON sidecar with the same rows. CLI: `sec-signals eval-chat`. Dashboard and signal-emission scoring stay unimplemented unless the chat report already exists and time remains.

**Rationale**: Spec makes the report required and the other two optional. JSON lets a later dashboard read the same results without rescoring.

**Alternatives considered**: Dashboard first — rejected. Signal eval in the same report — rejected because it must stay a separate result.

## 6. Failure handling and CI

**Decision**: If the chat, filing, or judge fails, or RAGAS returns a missing/`NaN` score, mark that item `failed` and write no invented score. Unit tests mock chat and judge. Live RAGAS runs only when `RUN_CHAT_RAGAS=1` and AWS credentials exist, and CI runs that live set only when chat or eval surfaces change.

**Rationale**: Matches FR-006 and the existing Phase-1 pattern that skips live judge work without credentials. Constitution IV still requires the judge gate when RAG surfaces change.

**Alternatives considered**: Fail the whole run on the first bad item — rejected because the report must still cover every question. Live Sonnet on every PR — rejected for cost.
