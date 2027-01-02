# Data Model: Cited 10-K Chat

**Feature**: `003-chat-10k-qa` | **Date**: 2026-12-30

No new durable store. These are request, reply, and browser-session shapes. Existing `Chunk` / OpenSearch documents stay unchanged.

## ChatSelection

| Field | Constraint |
|-------|------------|
| `ticker` | Required. One of `V`, `MA`, `PYPL`, `XYZ`, `COIN`. |
| `accession_number` | Required. Non-empty. The one concrete indexed filing. |
| `form` | Optional. `10-K` or `10-K/A` when known. |

A conversation uses exactly one selection. A new selection starts a new conversation.

## ChatTurn

| Field | Constraint |
|-------|------------|
| `role` | `user` or `assistant`. |
| `text` | Required. Non-empty after trim for a user question. |

History is an ordered list of prior turns from the current browser session only.

## ChatRequest

| Field | Constraint |
|-------|------------|
| `ticker` | Same as ChatSelection. |
| `accession_number` | Same as ChatSelection. |
| `question` | Required. Reject empty or whitespace-only. |
| `history` | Optional list of ChatTurn. Browser session only. Max 20 turns. |

## Citation

| Field | Constraint |
|-------|------------|
| `chunk_id` | Required. Must be one of the chunks retrieved for this turn. |
| `section` | Required. From that chunk. |
| `item` | Required. From that chunk. |
| `quote` | Required. Must appear in that chunk `text`. |
| `source_chunk` | Required on the reply. Full retrieved chunk text shown in the UI. |

## ChatReply

| Field | Constraint |
|-------|------------|
| `status` | `grounded` or `insufficient_evidence` or `filing_unavailable`. |
| `answer` | Required. For `insufficient_evidence`, states that the filing does not support an answer. |
| `citations` | Required list. At least one item when `grounded`. Empty when not grounded. |
| `disclaimer` | Required. Research / decision-support; not investment advice. |

Warehouse signal fields MUST NOT appear.

## Relationships

- ChatRequest → one ChatSelection
- ChatReply `grounded` → one or more Citation → one retrieved chunk of that accession
- ChatTurn history → ChatRequest; discarded when the browser session ends
