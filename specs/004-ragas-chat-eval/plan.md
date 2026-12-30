# Implementation Plan: RAGAS Evaluation of Cited 10-K Chat

**Branch**: `004-ragas-chat-eval` | **Date**: 2026-12-30 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/004-ragas-chat-eval/spec.md`

**Note**: Spec Kit short path. Decisions live in [research.md](./research.md). Implementation MUST NOT start until the spec 003 chat is available and the signal E2E is green.

## Summary

Score the cited 10-K chat on 10 fixed questions for one indexed `V` filing. Call the chat, judge with RAGAS on Bedrock Sonnet, and write a Markdown + JSON report. Dashboard and signal-emission scoring stay optional.

## Technical Context

**Language/Version**: Python 3.12

**Primary Dependencies**: `ragas`; `langchain-aws` (`ChatBedrockConverse`); existing boto3 Bedrock runtime; Typer CLI. No `langchain-openai`.

**Storage**: `fixtures/eval/chat_questions.json`; report files under the `--out` prefix. No warehouse write.

**Testing**: pytest with mocked chat and judge. Live RAGAS only with `RUN_CHAT_RAGAS=1` and AWS credentials.

**Target Platform**: Local/demo operator CLI against the AWS chat and Bedrock in `eu-west-1`.

**Project Type**: Library + CLI addition inside `sec_signals`.

**Performance Goals**: One 10-question run finishes in time for an interview review (target under 10 minutes).

**Constraints**: Judge model `eu.anthropic.claude-sonnet-4-5-20250929-v1:0`. Chat stays Haiku via the spec 003 path. No external model service. No chat behavior change. No LangGraph. No Terraform change: current Bedrock IAM resource is already `*`. Account must enable Sonnet model access.

**Scale/Scope**: 10 questions, 1 filing, 1 report. Optional dashboard and signal eval only if time remains.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Gate | Status |
|-----------|------|--------|
| **I. Hermetic Qualitative Signals** | Eval does not emit or replace the signal contract; chat stays off warehouse answers | **PASS** |
| **II. Auditable Provenance** | Report keeps cited chunk id/text and expected chunk for each grounded item | **PASS** |
| **III. Phased Scope Discipline** | Evaluation only; no ranking or paper broker | **PASS** |
| **IV. Verifiable Quality Gates** | Fixed set + RAGAS judge; live run gated on chat/eval surface changes | **PASS** |
| **V. Research Signals, Not Advice** | Report framed as research support | **PASS** |
| **Tech constraints** | Python; Bedrock judge; no external model API | **PASS** |

**Gate evaluation**: PASS before research and after Phase 1 design. No unjustified complexity.

## Project Structure

### Documentation (this feature)

```text
specs/004-ragas-chat-eval/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/eval-chat-cli.md
├── tasks.md
└── checklists/requirements.md
```

### Source Code (repository root)

```text
src/sec_signals/
├── eval/
│   ├── questions.py          # load and validate the fixed set
│   ├── chat_adapter.py       # call spec 003 chat; do not change chat
│   ├── judge.py              # Bedrock Sonnet + RAGAS
│   └── report.py             # Markdown + JSON report
├── cli/eval_chat_cmd.py
├── cli/main.py               # register eval-chat
└── config.py                 # judge model id; keep Haiku as generation default

fixtures/eval/chat_questions.json

tests/unit/
├── test_chat_eval_set.py
├── test_chat_eval_judge.py
└── test_chat_eval_report.py
```

**Structure Decision**: Single-package Python layout. No new service, dashboard app, or infra module for the MVP report.

## Complexity Tracking

> No constitution violations requiring justification.

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| — | — | — |
