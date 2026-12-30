# Tasks: RAGAS Evaluation of Cited 10-K Chat

**Input**: Design documents from `/specs/004-ragas-chat-eval/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/eval-chat-cli.md, quickstart.md

**Tests**: Unit tests with mocked chat and judge. Live RAGAS is optional and gated.

**Gate**: Do not start implementation until the spec 003 chat can answer one grounded question and the Phase-1 signal E2E is green.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: US1 report run, US2 question set, US3 AWS judge, US4 dashboard, US5 signal eval
- Include exact file paths

## Path Conventions

- Single project: `src/sec_signals/`, `tests/`, `fixtures/` at repository root

---

## Phase 1: Setup

**Purpose**: Dependencies and judge config. Generation default stays Haiku.

- [ ] T001 Add `ragas` and `langchain-aws` to `pyproject.toml`; do not add `langchain-openai`
- [ ] T002 Add judge model id `eu.anthropic.claude-sonnet-4-5-20250929-v1:0` in `src/sec_signals/config.py` without changing `DEFAULT_LLM_MODEL_ID`
- [ ] T003 [P] Create package `src/sec_signals/eval/__init__.py`

---

## Phase 2: Foundational

**Purpose**: Shared models and the chat adapter. Blocks every user story.

- [ ] T004 Add evaluation models for question, reply, score, and report in `src/sec_signals/eval/models.py` using the rules in `specs/004-ragas-chat-eval/data-model.md`
- [ ] T005 Implement chat adapter in `src/sec_signals/eval/chat_adapter.py` that calls the spec 003 chat and records answer text, citations, `source_chunk_id`, and `source_chunk_text`. Do not edit chat behavior.

**Checkpoint**: Adapter can be mocked. No story work before T004–T005.

---

## Phase 3: User Story 2 - Fixed question set (Priority: P1)

**Goal**: 10 inspectable questions on one indexed `V` filing, including one refusal item.

**Independent Test**: Load `fixtures/eval/chat_questions.json` and confirm 10 items, one filing, expected answers, expected chunks or insufficient evidence, and at least one refusal.

- [ ] T006 [P] [US2] Write `tests/unit/test_chat_eval_set.py` for set size, mixed-filing rejection, missing expected answer, and refusal chunk rules
- [ ] T007 [US2] Implement set loader/validator in `src/sec_signals/eval/questions.py`
- [ ] T008 [US2] Author `fixtures/eval/chat_questions.json` with exactly 10 questions for one indexed `V` `10-K` or `10-K/A`, including at least one `insufficient_evidence` item with null `expected_chunk_id`

**Checkpoint**: Set loads and is inspectable without a live judge.

---

## Phase 4: User Story 3 - Bedrock Sonnet judge (Priority: P1)

**Goal**: RAGAS scores come only from Bedrock Sonnet. Judge failure marks the item failed.

**Independent Test**: Mock the judge path; assert model id, no external model client, and a forced failure with no invented score.

- [ ] T009 [P] [US3] Write `tests/unit/test_chat_eval_judge.py` for Sonnet lock, RAGAS metrics `Faithfulness`, `FactualCorrectness`, `LLMContextRecall`, and failed-item handling
- [ ] T010 [US3] Implement judge wrapper in `src/sec_signals/eval/judge.py` using `ChatBedrockConverse` + `LangchainLLMWrapper` and explicit `ragas.evaluate(..., llm=...)`

**Checkpoint**: Judge path is AWS-only under mocks.

---

## Phase 5: User Story 1 - Chat report (Priority: P1) 🎯 MVP

**Goal**: Run the 10 questions against the chat and write the report.

**Independent Test**: With mocked chat and judge, `eval-chat` writes Markdown + JSON covering every question with reply, expected answer, cited chunk, expected chunk, and scores.

- [ ] T011 [P] [US1] Write `tests/unit/test_chat_eval_report.py` for required row fields, summary, failed rows, and absence of warehouse scores
- [ ] T012 [US1] Implement report writer in `src/sec_signals/eval/report.py`
- [ ] T013 [US1] Implement runner in `src/sec_signals/eval/runner.py` that asks the chat, scores replies, computes `chunk_match`, and writes the report
- [ ] T014 [US1] Add `sec-signals eval-chat` in `src/sec_signals/cli/eval_chat_cmd.py` and register it in `src/sec_signals/cli/main.py` per `specs/004-ragas-chat-eval/contracts/eval-chat-cli.md`

**Checkpoint**: MVP report works with mocks. Live run follows `quickstart.md` after the implementation gate.

---

## Phase 6: User Story 4 - Optional dashboard (Priority: P2)

**Goal**: Show the same scores as the report. Skip if time does not remain.

**Independent Test**: Dashboard, if built, matches the report rows. If skipped, the report still satisfies the feature.

- [ ] T015 [US4] OPTIONAL: If time remains after T014, add a read-only view in `src/sec_signals/eval/dashboard.py` that renders `reports/chat-eval.json`. Otherwise leave this task unchecked and stop.

---

## Phase 7: User Story 5 - Optional signal evaluation (Priority: P3)

**Goal**: Separate signal-emission report only after the chat report exists.

**Independent Test**: Chat report can be produced with no signal evaluation.

- [ ] T016 [US5] OPTIONAL: If time remains after T014, add a separate signal-eval report in `src/sec_signals/eval/signal_report.py`. Do not mix those scores into the chat report. Otherwise leave unchecked.

---

## Phase 8: Polish

- [ ] T017 [P] Extend `.github/workflows/ci.yml` so live chat RAGAS runs only when chat or `src/sec_signals/eval/` changes, and only with `RUN_CHAT_RAGAS=1`
- [ ] T018 Run `pytest tests/unit/test_chat_eval_set.py tests/unit/test_chat_eval_judge.py tests/unit/test_chat_eval_report.py -q` and the `quickstart.md` mocked checks
- [ ] T019 Confirm no LangGraph, no chat prompt/UI/API edits, and no Terraform change

---

## Dependencies & Execution Order

- Setup → Foundational → US2 → US3 → US1 (MVP)
- US4 and US5 only after US1, and only if time remains
- Polish after MVP
- US2 and US3 tests (`T006`, `T009`) can run in parallel after Foundational
- US1 depends on US2 and US3 because the report needs the set and the judge

### Parallel Example

```bash
# After T005:
# T006 question-set tests
# T009 judge tests
```

---

## Implementation Strategy

### MVP

1. T001–T005 setup and adapter
2. T006–T008 question set
3. T009–T010 Sonnet RAGAS judge
4. T011–T014 report CLI
5. Stop and validate the report

### Optional

- T015 dashboard
- T016 signal evaluation

Do not implement code in this docs PR.
