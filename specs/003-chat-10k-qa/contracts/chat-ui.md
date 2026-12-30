# Chat UI contract

**Feature**: `003-chat-10k-qa`

The demo UI is a single page served by the chat FastAPI app.

## Required controls

- Demo key field, sent as `x-api-key` on UI load and on `POST /v1/chat`.
- Ticker select limited to `V`, `MA`, `PYPL`, `XYZ`, `COIN`.
- Filing accession field for one concrete indexed `10-K` or `10-K/A`.
- Question box and send action.
- Visible research-not-advice disclaimer.

## Required reply display

Each assistant turn shows, together:

1. Answer text
2. Citations (`section` / `item` and `quote`)
3. Source chunk text for those citations

If `status` is `insufficient_evidence` or `filing_unavailable`, show that message and no invented citation.

## Session rules

- Store selection and prior turns in `sessionStorage` only.
- Send prior turns as `history` on the next question.
- Changing ticker or accession clears history.
- Closing the tab ends the conversation. No server-side history.

## Out of scope for the UI

Warehouse scores, RAGAS, ranking, and multi-filing answers.
