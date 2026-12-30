---
description: "Task list for cited 10-K chat"
---

# Tasks: Cited 10-K Chat

**Input**: Design documents from `/specs/003-chat-10k-qa/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/

**Tests**: Included. Chat is a RAG surface; constitution IV needs grounding, refusal, and demo-key checks. Spec did not require TDD-first wording.

**Gate**: Do not start T001 until the Phase-1 signal E2E is green.

**Organization**: Setup, foundation, then one phase per user story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Different files, no dependency on an incomplete task
- **[Story]**: US1 cited answer, US2 refusal, US3 browser session, US4 demo key
- Every task names a file path

## Path Conventions

- Single project: `src/sec_signals/`, `tests/`, `infra/` at repository root

---

## Phase 1: Setup

**Purpose**: Package and module skeleton. Blocked on the E2E gate.

- [ ] T001 Confirm signal E2E is green using `docs/phase1-e2e-aws.md` before any chat code change
- [ ] T002 Add `fastapi`, `uvicorn`, and `langchain-aws` to `pyproject.toml`
- [ ] T003 [P] Create `src/sec_signals/chat/__init__.py` and empty `src/sec_signals/chat/static/` for the UI

**Checkpoint**: Dependencies install; no chat behavior yet.

---

## Phase 2: Foundational

**Purpose**: Shared models, filing-scoped retrieval, and FastAPI shell. Blocks all stories.

- [ ] T004 Create chat models in `src/sec_signals/chat/models.py`: `ticker` one of `V`, `MA`, `PYPL`, `XYZ`, `COIN`; `accession_number` minLength 1; `question` minLength 1; `history` max 20 turns; `status` enum `grounded` | `insufficient_evidence` | `filing_unavailable`
- [ ] T005 [P] Implement filing-scoped retrieve in `src/sec_signals/chat/retrieve.py` using Titan embed + `OpenSearchClient.knn_search` with `ticker` and `accession_number`, `k=5`; do not read the warehouse
- [ ] T006 Create FastAPI app shell in `src/sec_signals/chat/app.py` with `GET /` UI mount and `POST /v1/chat` stub matching `specs/003-chat-10k-qa/contracts/chat.openapi.yaml`
- [ ] T007 [P] Add unit coverage for accession-filtered retrieve in `tests/unit/test_chat_retrieve.py`

**Checkpoint**: Models and filtered retrieve exist; stories can start.

---

## Phase 3: User Story 1 - Ask a cited question about one 10-K (Priority: P1) 🎯 MVP

**Goal**: One selected filing returns answer text, citations, and source chunk. Warehouse stays out.

**Independent Test**: Mocked retrieve + model; `POST /v1/chat` for ticker V and one accession returns `grounded` with at least one citation whose `quote` is in that chunk text.

- [ ] T008 [P] [US1] Add answer unit tests in `tests/unit/test_chat_answer.py` for a grounded reply with `chunk_id`, `section`, `item`, `quote`, and `source_chunk`
- [ ] T009 [US1] Implement LangChain `ChatBedrockConverse` answering in `src/sec_signals/chat/answer.py` using Haiku id `eu.anthropic.claude-haiku-4-5-20251001-v1:0`; cite only retrieved chunks
- [ ] T010 [US1] Wire `POST /v1/chat` in `src/sec_signals/chat/app.py` to retrieve + answer and return `disclaimer` research-not-advice
- [ ] T011 [US1] Render answer, citations, and source chunk together in `src/sec_signals/chat/static/index.html`

**Checkpoint**: US1 works with mocks for one indexed filing.

---

## Phase 4: User Story 2 - Refuse when the filing does not support an answer (Priority: P1)

**Goal**: No supporting evidence means `insufficient_evidence` and no invented quote.

**Independent Test**: Empty retrieve or a warehouse-only question returns `insufficient_evidence` and `citations` = [].

- [ ] T012 [P] [US2] Extend `tests/unit/test_chat_answer.py` for empty hits and a warehouse-score question
- [ ] T013 [US2] Drop citations whose `chunk_id` was not retrieved or whose `quote` is not in that chunk `text` in `src/sec_signals/chat/answer.py`; if none remain, return `insufficient_evidence`
- [ ] T014 [US2] Return `filing_unavailable` from `src/sec_signals/chat/app.py` when the accession has no indexed chunks

**Checkpoint**: US1 and US2 both hold: cite when grounded, refuse otherwise.

---

## Phase 5: User Story 3 - Continue the same conversation in the browser (Priority: P2)

**Goal**: Follow-ups use browser-session history and stay on the selected filing.

**Independent Test**: Second request with `history` stays on the same accession; clearing session storage drops prior turns.

- [ ] T015 [US3] Accept `history` (max 20 turns) on `POST /v1/chat` in `src/sec_signals/chat/app.py` and pass it into `src/sec_signals/chat/answer.py`; do not persist history server-side
- [ ] T016 [US3] Store selection and turns in `sessionStorage` in `src/sec_signals/chat/static/index.html`; clear history when ticker or accession changes

**Checkpoint**: Follow-up works in one tab; a new session starts empty.

---

## Phase 6: User Story 4 - Open the demo chat only with the demo key (Priority: P2)

**Goal**: UI and API reject missing/wrong `x-api-key`. Chat runs on ECS Fargate.

**Independent Test**: Request without the key returns 401; request with the key can ask one question. UI shows the disclaimer.

- [ ] T017 [P] [US4] Add contract tests in `tests/contract/test_chat_api.py` for 401 without key, 400 on empty `question`, and 200 grounded shape from `specs/003-chat-10k-qa/contracts/chat.openapi.yaml`
- [ ] T018 [US4] Require `x-api-key` against `DEMO_API_KEY` on `GET /` and `POST /v1/chat` in `src/sec_signals/chat/app.py`; fail closed
- [ ] T019 [US4] Add chat ECS Fargate task/service and demo-key env in `infra/modules/compute/main.tf`, reusing `/<name_prefix>/demo-api-key`
- [ ] T020 [US4] Show the research-not-advice disclaimer on `src/sec_signals/chat/static/index.html`

**Checkpoint**: Demo chat is key-gated on the AWS path.

---

## Phase 7: Polish & Cross-Cutting Concerns

- [ ] T021 Run `specs/003-chat-10k-qa/quickstart.md` automated checks: `pytest tests/unit/test_chat_retrieve.py tests/unit/test_chat_answer.py tests/contract/test_chat_api.py -q`
- [ ] T022 [P] Keep RAGAS, LangGraph, Lex, and warehouse Q&A out of `src/sec_signals/chat/`
- [ ] T023 Manual demo of live steps in `specs/003-chat-10k-qa/quickstart.md` against the chat URL after Terraform apply; Jorge confirms E2E was already green

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup**: Starts only after signal E2E is green
- **Foundational**: Depends on Setup; blocks all stories
- **US1 then US2**: P1 path; US2 uses US1 answer plumbing
- **US3**: Depends on US1 reply shape
- **US4**: Depends on the FastAPI shell; can overlap US3 after T006
- **Polish**: After the stories included in the demo

### User Story Dependencies

- **US1**: After Phase 2
- **US2**: After US1 answer path
- **US3**: After US1
- **US4**: After T006; UI disclaimer can follow T011

### Parallel Opportunities

- T003 with T002 after T001
- T005 and T007 after T004
- T008 while T009 is designed, then T009
- T012 with T015 if US2/US3 files do not collide
- T017 with T016 (test vs UI file)

---

## Parallel Example: User Story 1

```bash
# After foundation:
Task: "Add answer unit tests in tests/unit/test_chat_answer.py"
# Then sequentially, same answer path:
Task: "Implement LangChain ChatBedrockConverse answering in src/sec_signals/chat/answer.py"
Task: "Wire POST /v1/chat in src/sec_signals/chat/app.py"
```

---

## Implementation Strategy

### MVP First

1. Confirm E2E gate, then Setup + Foundational
2. US1 + US2 (cited answer and refusal)
3. Stop and validate with mocked tests
4. Add US3 session history and US4 demo key + Fargate

### Incremental Delivery

1. Foundation ready
2. US1 cited reply
3. US2 refusal
4. US3 browser follow-up
5. US4 key gate and AWS chat service

MVP for an interview is US1+US2 on the local FastAPI app with the demo key from US4 if the UI is already gated.

---

## Notes

- 23 tasks. Format: checkbox, ID, optional [P], story label on US phases, file path.
- US1: 4 tasks. US2: 3. US3: 2. US4: 4. Setup 3. Foundational 4. Polish 3.
- Do not implement RAGAS or LangGraph in this list.
