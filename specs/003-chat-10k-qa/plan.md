# Implementation Plan: Cited 10-K Chat

**Branch**: `003-chat-10k-qa` | **Date**: 2026-12-30 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/003-chat-10k-qa/spec.md`

**Note**: Spec Kit **short** path. Supporting artifacts stay brief: [research.md](./research.md), [data-model.md](./data-model.md), [contracts/](./contracts/), [quickstart.md](./quickstart.md).

**Gate**: Do not start implementation until the Phase-1 signal E2E is green (`demo-index-emit` SUCCEEDED after index, retrieve, and validated emit). This plan does not wait on that gate.

## Summary

Add a cited chat over one indexed 10-K or 10-K/A. FastAPI serves a small chat UI and `POST /v1/chat` on a new ECS Fargate service. Retrieval reuses Titan + OpenSearch kNN, filtered to the selected ticker and accession. Generation uses Bedrock Haiku through LangChain `ChatBedrockConverse`. The model may cite only retrieved chunks; otherwise the reply is insufficient evidence. Browser `sessionStorage` holds turn history. Both UI and API require the existing demo key. Warehouse reads, RAGAS, and LangGraph stay out.

## Technical Context

**Language/Version**: Python 3.12

**Primary Dependencies**: Existing — boto3, pydantic, pytest, Titan embed, OpenSearch client, `DEMO_API_KEY`. New — FastAPI, uvicorn, langchain-aws (`ChatBedrockConverse`). No LangGraph.

**Storage**: Read-only OpenSearch Serverless index `sec-10k-chunks`. No new store. Chat history lives in the browser session only.

**Testing**: pytest with mocked embed, search, and chat model. Contract tests for the chat HTTP shape. Live AWS is a later operator check, after the E2E gate.

**Target Platform**: New ECS Fargate service + task in the existing demo cluster, `eu-west-1`, fronted for the chat UI/API. Terraform under `infra/`.

**Project Type**: Web service + static chat UI inside `sec_signals`, plus Terraform for the chat runtime.

**Performance Goals**: Typical single-filing question returns a displayed reply within 30 seconds on the demo path.

**Constraints**: One ticker + one accession per turn; no warehouse; no invented citations; demo key required; research-not-advice; signal schema unchanged; implementation blocked until signal E2E is green.

**Scale/Scope**: Demo universe V, MA, PYPL, XYZ, COIN; one filing at a time; interview demo, not multi-tenant SaaS.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Gate | Status |
|-----------|------|--------|
| **I. Hermetic Qualitative Signals** | Chat does not emit factors or bypass the signal contract | **PASS** |
| **II. Auditable Provenance** | Citations must match a retrieved chunk of the selected filing | **PASS** |
| **III. Phased Scope Discipline** | Post-E2E chat only; no ranking, paper broker, or new forms | **PASS** |
| **IV. Verifiable Quality Gates** | Unit + contract tests for grounding, refusal, and demo key; RAGAS is a later spec | **PASS** |
| **V. Research Signals, Not Advice** | UI and API carry the existing research-not-advice disclaimer | **PASS** |
| **Tech constraints** | Python; Terraform for the new chat runtime; Bedrock Haiku; AWS vector store | **PASS** |

**Gate evaluation**: PASS. Chat is a later demo surface. It does not change hermetic emit.

**Post-design re-check**: PASS. Contracts keep chat off the warehouse and off the signal schema.

## Project Structure

### Documentation (this feature)

```text
specs/003-chat-10k-qa/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── chat.openapi.yaml
│   └── chat-ui.md
├── spec.md
├── tasks.md
└── checklists/requirements.md
```

### Source Code (repository root)

```text
src/sec_signals/
├── chat/
│   ├── __init__.py
│   ├── models.py              # request/reply/citation models
│   ├── retrieve.py            # filing-scoped kNN over existing OpenSearchClient
│   ├── answer.py              # LangChain Haiku + citation check
│   ├── app.py                 # FastAPI UI + POST /v1/chat + demo key
│   └── static/index.html      # chat UI; sessionStorage history
├── retrieve/opensearch_client.py  # reuse knn_search filters
└── config.py                  # existing Haiku / AOSS / region settings

infra/modules/compute/main.tf  # chat ECS service, reused demo key
pyproject.toml                 # fastapi, uvicorn, langchain-aws

tests/
├── unit/test_chat_answer.py
├── unit/test_chat_retrieve.py
└── contract/test_chat_api.py
```

**Structure Decision**: Keep the existing `src/sec_signals` package. Add a `chat` module and a Fargate service. Do not reuse the Lambda batch-emit API as the chat host.

## Complexity Tracking

> No constitution violations requiring justification.

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| — | — | — |
