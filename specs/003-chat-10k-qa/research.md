# Research: Cited 10-K Chat

**Feature**: `003-chat-10k-qa` | **Date**: 2026-12-30

All Technical Context items are resolved. No remaining `NEEDS CLARIFICATION`.

## Decision 1: Generation path

**Decision**: LangChain `ChatBedrockConverse` (`langchain-aws`) with the existing Haiku id `eu.anthropic.claude-haiku-4-5-20251001-v1:0` in `eu-west-1`, temperature 0.

**Rationale**: Decision record locks Bedrock Haiku via LangChain. Converse is already the project generation API. LangGraph stays out.

**Alternatives considered**: Direct `BedrockConverseClient` — rejected because LangChain is locked. Sonnet — rejected for chat generation; Sonnet is reserved for later RAGAS.

## Decision 2: Retrieval

**Decision**: New `chat/retrieve.py` embeds the question with Titan V2 and calls existing `OpenSearchClient.knn_search` with `ticker` and `accession_number` filters, `k=5`. Do not call `FactorRetriever` or the warehouse.

**Rationale**: Factor queries are signal-pipeline specific. Chat questions are free text over one filing. `knn_search` already filters accession.

**Alternatives considered**: Reuse factor queries — wrong questions. Unfiltered ticker search — can cite the wrong filing.

## Decision 3: Grounding and refusal

**Decision**: Prompt Haiku to answer only from retrieved chunks and to return JSON with `status`, `answer`, and citations (`chunk_id`, `section`, `item`, `quote`). Server drops any citation whose `chunk_id` was not retrieved or whose quote is not in that chunk text. If status is grounded but no valid citation remains, return `insufficient_evidence` with no quote.

**Rationale**: Spec requires visible citations and source chunks, and forbids invention.

**Alternatives considered**: Trust model citations without a check — fails provenance. Free-text answers without structured citations — UI cannot show a reliable source chunk.

## Decision 4: HTTP host and UI

**Decision**: FastAPI + uvicorn on a new ECS Fargate service. FastAPI serves `chat/static/index.html` and `POST /v1/chat`. Demo key uses header `x-api-key` and the existing `DEMO_API_KEY` / SSM parameter. Fail closed when the key is missing or wrong.

**Rationale**: Decision record locks own chat UI and FastAPI on ECS Fargate. Existing emit API is Lambda re-emit only.

**Alternatives considered**: Extend Lambda batch-emit — wrong runtime and contract. Amazon Q / Lex — out of scope; they hide retrieval and citations.

## Decision 5: Multi-turn history

**Decision**: Browser `sessionStorage` keeps the selected ticker, accession, and prior turns. Each request sends that history. The server stores no conversation. Changing ticker or filing clears history. Closing the tab ends the session.

**Rationale**: Spec locks history in the browser session.

**Alternatives considered**: Server session store — out of scope.

## Decision 6: Implementation start gate

**Decision**: Tasks may be written now. Code, image build, and Terraform apply wait until signal E2E is green.

**Rationale**: Spec FR-008. Planning is not implementation.
