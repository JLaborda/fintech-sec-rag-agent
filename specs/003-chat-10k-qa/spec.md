# Feature Specification: Cited 10-K Chat

**Feature Branch**: `003-chat-10k-qa`

**Created**: 2026-12-30

**Status**: Draft

**Input**: User description: "Chat RAG over the text of one concrete 10-K for one ticker, with citations. Warehouse signals stay out. Grounded answers only; if there is no evidence, say so and do not invent. Multi-turn chat; history lives in the browser session. Each answer shows the text, the citations, and the source chunk. Dedicated chat UI and HTTP API on AWS, gated by a demo key. Do not start this feature until the signal E2E is green. RAGAS evaluation is a later spec. LangGraph is out of scope."

**Dependency**: Implementation MUST NOT start until the Phase-1 signal E2E is green: a 10-K lands in the lake, chunks are indexed, retrieval and validated emission succeed, and the demo orchestration run reaches success. Writing this spec does not wait on that gate.

**Related**: Decision record (30 Dec 2026) locks chat scope. RAGAS over this chat is a separate later spec.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Ask a cited question about one 10-K (Priority: P1)

A demo operator picks one ticker and one already-indexed 10-K (or 10-K/A), asks a question about that filing’s text, and sees a short answer plus the citations and the source chunk that support it. The chat does not answer from warehouse signals.

**Why this priority**: A cited, inspectable answer over one filing is the whole interview demo for this feature.

**Independent Test**: With one indexed demo filing and a valid demo key, ask a question whose answer is in that filing and confirm the reply shows answer text, at least one citation into that filing, and the source chunk text.

**Acceptance Scenarios**:

1. **Given** ticker V and one indexed V 10-K are selected and the demo key is present, **When** the operator asks a question answered by that filing’s text, **Then** the chat returns an answer, one or more citations into that same filing, and the source chunk for each citation.
2. **Given** the same selection, **When** the operator asks about warehouse signal scores or another company’s filing, **Then** the chat does not use warehouse signals and does not cite a different filing.
3. **Given** a completed answer, **When** the operator reads the reply, **Then** the answer text, the citations, and the source chunk are visible together on that turn.

---

### User Story 2 - Refuse when the filing does not support an answer (Priority: P1)

The same operator needs the chat to say when the selected filing has no supporting evidence, instead of inventing a fact or a citation.

**Why this priority**: Invented filing facts would break the demo and the project’s provenance rules.

**Independent Test**: Ask a question that the selected filing cannot answer (including a question that is only about warehouse signals) and confirm the reply states that evidence is insufficient and contains no invented quote or citation.

**Acceptance Scenarios**:

1. **Given** a selected indexed filing, **When** the question cannot be answered from that filing’s retrieved text, **Then** the chat says there is not enough evidence and does not invent an answer, quote, or citation.
2. **Given** a question that asks only for a warehouse signal, **When** the chat replies, **Then** it does not present a signal score as if it came from the filing text.

---

### User Story 3 - Continue the same conversation in the browser (Priority: P2)

The operator asks a follow-up in the same browser session. Prior turns from that session are available to the chat. Closing the session ends that history. The ticker and filing stay the ones selected for the conversation.

**Why this priority**: Interview demos need follow-ups (“what about Item 1A?”), but durable server-side history is not required.

**Independent Test**: In one browser session, ask a question and then a follow-up that depends on the prior turn; confirm the follow-up stays on the same ticker and filing and can use that session’s prior turns. Start a new session and confirm the old turns are gone.

**Acceptance Scenarios**:

1. **Given** a first answer in the current browser session, **When** the operator asks a follow-up about the same filing, **Then** the chat uses that session’s prior turns and still scopes retrieval to the selected ticker and filing.
2. **Given** an in-progress conversation, **When** the browser session ends, **Then** that conversation history is no longer available.
3. **Given** a conversation scoped to one filing, **When** the operator selects a different ticker or filing, **Then** later questions use the new selection only.

---

### User Story 4 - Open the demo chat only with the demo key (Priority: P2)

The chat UI and its HTTP API run on AWS for the interview demo. Both require the demo key. Answers are research support, not investment advice.

**Why this priority**: The demo must be reachable and not left as an open anonymous chat.

**Independent Test**: Call the chat with the demo key and complete one question; call it without the key and confirm the question is rejected. Confirm the UI presents the reply as research support, not advice.

**Acceptance Scenarios**:

1. **Given** the AWS demo is up, **When** the operator opens the chat UI with the demo key, **Then** they can select one ticker and one filing and ask a question.
2. **Given** a chat request without the demo key, **When** it is sent to the UI or the HTTP API, **Then** the request is rejected and no answer is generated.
3. **Given** any chat reply, **When** it is shown, **Then** it is framed as research / decision support, not investment advice.

---

### Edge Cases

- Selected filing is not indexed: the chat says the filing is unavailable and does not invent an answer.
- Empty or whitespace-only question: the chat asks for a question and does not produce an answer.
- Citation cannot be tied to a retrieved chunk of the selected filing: that citation is not shown, and if no grounded citation remains the turn becomes an insufficient-evidence reply.
- Follow-up arrives after the browser session was cleared: treated as a new conversation on the current selection.
- Demo key is missing or wrong: reject; do not fall back to anonymous access.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Chat MUST answer questions only about the text of one operator-selected ticker and one concrete indexed filing (`10-K` or `10-K/A`). Warehouse signals MUST stay out of answers and citations.
- **FR-002**: Every grounded answer MUST show the answer text, the supporting citation or citations, and the source chunk for those citations.
- **FR-003**: When the selected filing does not support an answer, the chat MUST say that evidence is insufficient and MUST NOT invent facts, quotes, or citations.
- **FR-004**: Chat MUST support multiple turns in one browser session. Conversation history MUST live in that browser session and MUST NOT require a server-side conversation store.
- **FR-005**: Retrieval and citations for a turn MUST stay limited to the ticker and filing selected for that conversation.
- **FR-006**: The feature MUST provide a dedicated chat UI and an HTTP API, both deployed on AWS, and both MUST require the demo key.
- **FR-007**: Chat replies MUST be framed as research / decision support and MUST NOT be presented as investment advice. Chat MUST NOT emit or replace the hermetic signal contract.
- **FR-008**: Implementation of this feature MUST NOT start until the Phase-1 signal E2E is green, as defined in the Dependency note above.

### Key Entities

- **Chat selection**: The one ticker and one filing accession in scope for the conversation.
- **Chat turn**: One question and one reply in the browser session, including prior turns from that same session when present.
- **Citation**: A pointer into the selected filing (section or item and quoted text) that can be checked against the source chunk.
- **Source chunk**: The retrieved filing excerpt shown with the answer so the operator can see the evidence.
- **Insufficient-evidence reply**: A turn that states the filing does not support an answer and includes no invented citation.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: On a demo filing, an operator can select one ticker and one filing, ask one in-filing question, and see answer text, citations, and source chunk in a single reply.
- **SC-002**: In a check of questions the selected filing cannot answer, 100% of replies state insufficient evidence and 0 replies include an invented quote or citation.
- **SC-003**: A follow-up asked in the same browser session stays on the selected filing and can use that session’s prior turn; after the session ends, those prior turns are unavailable.
- **SC-004**: 100% of chat attempts without the demo key are rejected; a request with the key can complete one grounded question on the deployed demo.
- **SC-005**: A reviewer can confirm every shown citation belongs to the selected filing and that warehouse signal scores are absent from chat answers.

## Out of scope

- RAGAS evaluation of this chat (fixed questions, judge, report, optional dashboard): later, separate spec.
- LangGraph.
- Lex and Amazon Q Business.
- Warehouse signal Q&A, ranking, paper broker, and non-10-K / 10-K/A sources.
- Server-side or cross-device conversation history.
- Starting implementation before the signal E2E is green.

## Assumptions

- Locked delivery choices, not reopened here: generation uses the project’s Bedrock Haiku model through LangChain; the chat UI and FastAPI service run on ECS Fargate in AWS; access uses the demo key.
- The filing is already indexed by the existing Phase-1 path. This feature does not re-ingest or re-index.
- Demo tickers remain V, MA, PYPL, XYZ, and COIN. The operator names one of them plus one concrete filing of that ticker.
- A 10-K/A is allowed when that amendment is the selected concrete filing.
- “Signal E2E green” means the existing demo path can take a 10-K through index, retrieval, validated emission, and a successful orchestration run.
- Latency target for a typical single-filing question on the demo path: the operator sees the reply within 30 seconds.
- Research-not-advice framing and existing provenance rules still apply. This chat does not change the hermetic signal schema.
