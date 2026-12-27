# How Twiggy handles an order

The browser, agent and MCP adapter share one FastAPI deployment. The catalogue,
cart and order routes are the only place where commerce operations run.

```mermaid
flowchart LR
  UI[React] -->|chat + bearer| Genie
  UI -->|voice clip| Voice
  Voice -->|transcription| Groq
  Voice -->|text| UI
  Genie <-->|allowed tools + conversation| Models[Gemini or Groq]
  Genie -->|MCP client| MCP["/mcp"]
  Client[External MCP client] -->|bearer| MCP
  MCP --> API[Commerce routes]
  UI -->|profile, menu, cart reads, orders| API
  API --> DB[(PostgreSQL)]
```

## A turn, step by step

1. The client obtains a random bearer token through signup, login or the
   evaluation endpoint. `twiggy/auth.py` checks expiry and resolves the user
   from the stored token digest. No tool takes a user ID.
2. For speech, `twiggy/voice.py` sends a bounded recording to Groq Whisper.
   Transcription alone does not edit a cart or place an order. The browser
   submits the text as a new chat message.
3. `twiggy/genie.py` handles explicit commands and confirmations in Python.
   For free text it offers a subset of discovered MCP schemas to Gemini, with
   Groq as a fallback. A model can request a preview, but it cannot call
   `place_order` or `cancel_order`. The model never receives a confirmation ID.
4. For “Order something spicy under ₹300”, Genie can read the cart, cap the
   search by the remaining budget, add a match to an empty cart, and stop
   at a preview. For a regular search, the user selects a result. Tool events
   stream as the calls happen. The reply is rendered from structured results
   and sent line by line, not streamed from model tokens.
5. `twiggy_mcp/server.py` verifies the bearer token. `twiggy_mcp/tools.py`
   maps typed tool inputs to the same authenticated HTTP routes the UI uses.
   An in-process ASGI transport runs the full MCP protocol and HTTP validation
   without connecting to a second server.
6. `twiggy/catalogue.py` returns eligible dishes. Restaurant descriptions stay
   out of results and prompts. `twiggy/cart.py` validates every edit. A failed
   edit rolls back, including the removal half of a swap.
7. `twiggy/orders.py` rechecks the cart at checkout. A new `yes` after the
   preview submits the pending ID. Above ₹2,000, the first approval only
   issues a fresh second-stage ID. The next approval must be a separate turn.
   External MCP clients must show the preview and collect consent themselves.

## State and concurrency

| Data | Lifetime and ownership |
| --- | --- |
| User and auth sessions | PostgreSQL; profile, Argon2id password hash for registered users, revocable 30-day token digests |
| Restaurant and dish | Shared catalogue, stable seed IDs; availability uses `is_open` |
| Cart and lines | One cart per user, one restaurant, versioned on edits; `max_total` can tighten the profile ceiling |
| Confirmation | User-bound digest, five-minute expiry, full preview snapshot, stage and consumption time |
| Order and lines | Snapshot of item names, prices, quantities and destination; simulator derives progress from placement time |
| Chat | PostgreSQL per bearer digest; six recent model exchanges and 20 display exchanges; transaction-scoped advisory locks reject overlapping turns with 409 |

Cart, profile and checkout writes lock the same user row. A successful checkout
consumes the confirmation, inserts the order and clears the cart in one
transaction. Editing then restoring an identical cart cannot reuse an earlier
approval because the cart version changed. Chat context and pending approvals
survive function restarts alongside carts, users and orders. Completed chat
state commits before the final SSE event. Logout removes the session's chat
state. Interrupted requests require checking the cart/orders before retrying.

See [the developer guide](docs/guide.md) for payloads, ETA, filters, expiry,
status timings and the cancellation cutoff.
