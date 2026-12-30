# Feature Specification: RAGAS Evaluation of Cited 10-K Chat

**Feature Branch**: `004-ragas-chat-eval`

**Created**: 2026-12-30

**Status**: Draft

**Input**: User description: "RAGAS evaluation of the chat RAG, using the closed 30 Dec 2026 decisions. Evaluate the chat first. Signal emission evaluation only if time remains. Judge is Bedrock Sonnet, not an external API. About 10 fixed questions on 1 or 2 filings, with expected answer and the chunk that should be cited. First deliverable is a report. A dashboard only if time remains. Depends on the chat RAG spec and on the signal E2E being green before implementation. LangGraph is out of scope."

**Dependency**: Implementation MUST NOT start until (1) the cited 10-K chat from `specs/003-chat-10k-qa` can answer a grounded question on an indexed filing, and (2) the Phase-1 signal E2E is green: a 10-K lands in the lake, chunks are indexed, retrieval and validated emission succeed, and the demo orchestration run reaches success. Writing this spec does not wait on those gates.

**Related**: Decision record (30 Dec 2026) locks evaluation scope. This spec covers the RAGAS work that `specs/003-chat-10k-qa` left for later.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Score the chat on a fixed question set (Priority: P1)

A demo operator runs the evaluation over the cited 10-K chat. The run uses about 10 fixed questions on 1 or 2 already-indexed filings. Each question has an expected answer and the chunk that should be cited. The project’s AWS judge scores the chat replies. The operator reads a report. The run does not change chat answers and does not emit warehouse signals.

**Why this priority**: A bounded, repeatable score of the chat is the evaluation demo. Without it, cited answers cannot be checked beyond a one-off look.

**Independent Test**: With the chat available on 1 or 2 indexed demo filings, run the fixed set and confirm the report lists every question with the chat reply, the expected answer, the cited chunk, the expected chunk, and a judge score.

**Acceptance Scenarios**:

1. **Given** the cited chat can answer on the selected indexed filing or filings, **When** the operator runs the evaluation, **Then** every question in the fixed set is asked of that chat and the report includes each question, the chat reply, the expected answer, the chunk the chat cited, the chunk that should have been cited, and a judge score.
2. **Given** a completed run, **When** the operator reads the report, **Then** the report covers the chat only and does not present warehouse signal scores as chat answers.
3. **Given** the same fixed set and the same chat, **When** the evaluation is run again, **Then** the same questions, expected answers, and expected chunks are used.

---

### User Story 2 - Keep the question set small, fixed, and inspectable (Priority: P1)

The person who prepares the demo needs a small golden set: about 10 questions on 1 or 2 filings. Each item names the ticker, the filing, the question, the expected answer, and the chunk that should be cited. The set includes at least one question the selected filing cannot answer.

**Why this priority**: The report is only useful if every question can be checked by hand against the filing.

**Independent Test**: Open the fixed set and confirm it has about 10 items, uses only 1 or 2 filings, and each item has an expected answer plus either an expected source chunk or an expected insufficient-evidence reply. Confirm at least one item expects insufficient evidence.

**Acceptance Scenarios**:

1. **Given** the evaluation set, **When** a reviewer inspects it, **Then** it contains about 10 questions, each tied to one ticker and one filing from a set of 1 or 2 filings.
2. **Given** any question in the set, **When** a reviewer inspects that item, **Then** the item shows the expected answer and the chunk that should be cited, or states that the expected reply is insufficient evidence with no citation.
3. **Given** the set, **When** a reviewer looks for refusal coverage, **Then** at least one question cannot be answered from the selected filing.

---

### User Story 3 - Judge only with the project’s AWS model path (Priority: P1)

The evaluation judge uses the project’s AWS model path. It does not call an external model service. Scores in the report come from that judge. A failed judge call is recorded as a failed item; the run does not invent a score.

**Why this priority**: The project runtime path is AWS. An external judge would break that constraint and the demo’s cost boundary.

**Independent Test**: Run the evaluation and confirm judging uses the project AWS model path and that the report contains no result that required an external model service. Force one judge failure and confirm that item is marked failed without a made-up score.

**Acceptance Scenarios**:

1. **Given** a chat reply for a fixed question, **When** the judge scores it, **Then** the score is produced on the project AWS path.
2. **Given** the evaluation is configured, **When** a run starts, **Then** it does not call an external model service for judging or for the chat under test.
3. **Given** the judge call fails for one question, **When** the report is written, **Then** that question is marked failed and has no invented score.

---

### User Story 4 - Show the same scores on a dashboard (Priority: P2)

If time remains after the report works, the operator can open a dashboard that shows the same per-question scores and summary as the report. The report remains the required deliverable.

**Why this priority**: A dashboard helps an interview, but the report already delivers the evaluation.

**Independent Test**: After a completed run, open the dashboard and confirm it shows the same questions, scores, and expected chunks as the report. If the dashboard is not built, the report alone still satisfies the feature.

**Acceptance Scenarios**:

1. **Given** a completed evaluation report, **When** the operator opens the dashboard, **Then** the dashboard shows the same per-question scores and the same summary as that report.
2. **Given** the dashboard is not available, **When** the operator finishes a run, **Then** the report is still complete and readable without it.

---

### User Story 5 - Score signal emission only after the chat report (Priority: P3)

If time remains after the chat report is done, the same evaluation style may be applied to signal emission. This story does not start until the chat report exists. It does not replace the chat report.

**Why this priority**: The closed decision is chat first. Signal scoring is extra.

**Independent Test**: Confirm the chat report can be produced with no signal-emission evaluation. If a signal run is added later, confirm it is a separate report and does not change the chat scores.

**Acceptance Scenarios**:

1. **Given** the chat evaluation report is complete, **When** time remains, **Then** a separate evaluation of signal emission MAY be run and reported.
2. **Given** no time remains, **When** the feature is reviewed, **Then** the missing signal evaluation does not fail the chat report.

---

### Edge Cases

- Chat from `specs/003-chat-10k-qa` is not available: the evaluation does not start and does not invent replies.
- A selected filing is not indexed: that question is marked failed; the chat is not asked to invent an answer.
- Chat returns insufficient evidence on a question that has an expected answer: the report records the refusal and the judge scores it against the expected answer.
- Chat invents a quote or cites a chunk other than the expected chunk: the report records the mismatch.
- Judge call fails or times out: that item is marked failed; no score is invented.
- Question set is empty or a question lacks an expected answer or expected chunk: the run does not start and says the set is incomplete.
- Dashboard or signal-emission evaluation is skipped: the chat report still counts as the deliverable.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The evaluation MUST score the cited 10-K chat first. It MUST use a fixed set of about 10 questions on 1 or 2 already-indexed filings.
- **FR-002**: Each question in the set MUST include the ticker, the filing, the question text, the expected answer, and the chunk that should be cited. A refusal item MUST state that the expected reply is insufficient evidence and that no chunk should be cited.
- **FR-003**: A run MUST ask the chat each fixed question and MUST record the chat reply, the citation or citations, and the source chunk the chat showed.
- **FR-004**: The first deliverable MUST be a report. For every question the report MUST show the question, the chat reply, the expected answer, the cited chunk, the expected chunk, and the judge score. The report MUST also show a summary across the set.
- **FR-005**: The judge MUST use the project’s AWS model path. The evaluation MUST NOT use an external model service.
- **FR-006**: When the chat, the filing, or the judge fails for a question, the report MUST mark that item failed and MUST NOT invent a reply, citation, or score.
- **FR-007**: The evaluation MUST NOT change chat behavior, MUST NOT emit or replace the hermetic signal contract, and MUST NOT present scores as investment advice.
- **FR-008**: Implementation of this feature MUST NOT start until the chat RAG from `specs/003-chat-10k-qa` is available and the Phase-1 signal E2E is green, as defined in the Dependency note above.
- **FR-009**: A dashboard MAY be added only after the report exists, and only if time remains. If present, it MUST show the same results as the report.
- **FR-010**: Evaluation of signal emission MAY be added only after the chat report exists, and only if time remains. It MUST be a separate result and MUST NOT block the chat report.

### Key Entities

- **Evaluation question**: One fixed item: ticker, filing, question, expected answer, and the chunk that should be cited.
- **Evaluation set**: The about 10 questions on 1 or 2 filings used for a chat run.
- **Chat reply under test**: The answer text, citations, and source chunk returned by the cited 10-K chat for one question.
- **Judge score**: The score given to one chat reply on the project AWS path, compared with the expected answer and expected chunk.
- **Evaluation report**: The required written result of one run, with per-question rows and a summary.
- **Evaluation dashboard**: An optional view of the same report results.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An operator can run the fixed set (about 10 questions on 1 or 2 filings) and receive one report that covers 100% of those questions.
- **SC-002**: For every question in a successful run, a reviewer can see the chat reply, the expected answer, the cited chunk, the expected chunk, and a judge score in that report.
- **SC-003**: In a check of the fixed set, 100% of items name an expected answer and either the chunk that should be cited or an expected insufficient-evidence reply.
- **SC-004**: 100% of judge scores in the report come from the project AWS judge path; 0 scores come from an external model service.
- **SC-005**: When a question, filing, or judge call fails, 100% of those items are marked failed and 0 failed items contain an invented score.
- **SC-006**: A reviewer can accept the feature from the report alone. A dashboard or a signal-emission evaluation is optional and is not required for that acceptance.

## Out of scope

- Changing the cited 10-K chat, its UI, or its HTTP API.
- Signal emission evaluation as a required deliverable.
- A dashboard as a required deliverable.
- LangGraph.
- Lex and Amazon Q Business.
- External model services for the judge or for the chat under test.
- Warehouse signal Q&A inside the chat evaluation.
- Starting implementation before the chat RAG is available and the signal E2E is green.

## Assumptions

- Locked delivery choices, not reopened here: the judge is Bedrock Sonnet; the chat under test remains the `specs/003-chat-10k-qa` path (Bedrock Haiku through LangChain); evaluation uses RAGAS-style scoring of answer and citation quality; no external model API is the primary path.
- “About 10” means a fixed set of 10 questions unless a later plan records a count from 8 to 12. The set stays on 1 or 2 filings.
- The 1 or 2 filings are already indexed by the existing Phase-1 path. This feature does not re-ingest or re-index.
- Demo tickers remain V, MA, PYPL, XYZ, and COIN. Each question names one of them plus one concrete filing of that ticker.
- The expected chunk is the source chunk the chat should show for a grounded answer. Matching may use the chunk identity already shown by the chat.
- The existing Phase-1 golden set for hermetic signal emission stays in place. This feature does not replace it.
- “Signal E2E green” means the existing demo path can take a 10-K through index, retrieval, validated emission, and a successful orchestration run.
- “Chat RAG available” means an operator can ask one grounded question on an indexed filing and see answer text, citations, and the source chunk, as specified in `specs/003-chat-10k-qa`.
- A typical full run of the fixed set on the demo path finishes in time for an interview review; the operator can read the report without a dashboard.
- Research-not-advice framing and existing provenance rules still apply. This evaluation does not change the hermetic signal schema.
