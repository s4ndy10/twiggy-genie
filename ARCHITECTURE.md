# How Twiggy handles an order

The browser, agent and MCP adapter share one FastAPI deployment. The catalogue,
cart and order routes are the only place where commerce operations run.

```mermaid
flowchart LR
  UI[React] -->|chat + bearer| Genie
  UI -->|voice clip| Voice
  UI -->|listen| Speech[Browser speech synthesis]
  Voice -->|transcription| Groq
  Voice -->|text| UI
  Genie <-->|allowed tools + conversation| Models[Gemini or Groq]
  Genie -->|MCP client| MCP["/mcp"]
  Client[External MCP client] -->|bearer| MCP
  MCP --> API[Commerce routes]
  UI -->|profile, menu, cart reads, orders| API
  UI --> Groups[Shared group basket]
  Groups -->|host handoff, captured group rules| API
  UI --> Suggestions[India local-time suggestions]
  Suggestions --> API
  API --> DB[(PostgreSQL)]
```

## A turn, step by step

1. The client obtains a random bearer token through signup, login or the
   evaluation endpoint. `twiggy/auth.py` checks expiry and resolves the user
   from the stored token digest. No tool takes a user ID.
2. For speech, `twiggy/voice.py` sends a bounded recording to Groq Whisper.
   Transcription alone does not edit a cart or place an order. The browser
   submits the text as a new chat message. Whisper detects Hindi/English;
   the browser's speech engine reads replies on demand. Starting recording
   stops playback to avoid transcribing the assistant's own voice.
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
| Group | Host, one restaurant, budget, hashed invite, 24-hour expiry, status and version in PostgreSQL |
| Group members/items | User-bound contributions and dietary snapshots captured at join; members edit only their own quantities |

Cart, profile and checkout writes lock the same user row. A successful checkout
consumes the confirmation, inserts the order and clears the cart in one
transaction. Editing then restoring an identical cart cannot reuse an earlier
approval because the cart version changed. Chat context and pending approvals
survive function restarts alongside carts, users and orders. Completed chat
state commits before the final SSE event. Logout removes the session's chat
state. Interrupted requests require checking the cart/orders before retrying.

Group writes take the host's user lock and require the current group version.
Joining with incompatible restrictions fails atomically. Handoff freezes the
group and transfers its items and dietary rules to an empty host cart in one
transaction. The usual preview/approval pipeline places the order. Group rules
remain attached to the cart during subsequent edits and checkout, and clear
when the cart is emptied or ordered. Membership does not grant access to the
host's private profile, delivery address, auth token or order history.

## Trade-offs

- **Serverless persistence:** PostgreSQL holds chat state so workers can change.
  A transaction lock spans each turn; this uses a bounded connection while a
  provider responds. Timeouts bound abandoned work. Provider/database cold
  starts and free-tier quotas can still affect latency and availability.
- **Small agent:** Python controls workflow and formats tool results. This is
  easier to audit than an unrestricted planning loop but not every request is
  understood. Free-form Hinglish needs a model; common commands work directly.
- **Shared meals:** all members' captured diets/allergens apply to every dish.
  This is deliberately conservative and may leave no eligible menu. Preferences
  are snapshots at join; create a new group if they need to change. There is no
  split payment, member removal or reopening after handoff.
- **Voice:** browser speech synthesis avoids another service and can speak
  without a provider key. Available voices/pronunciation vary by device.
- **Suggestions:** time-of-day rules use India local time and the catalogue,
  not inferred tastes or invented weather. Empty categories fall back to
  profile-compatible options with an explicit explanation.
- **Simulation:** delivery progresses over 90 seconds; there is no payment,
  restaurant fulfilment, GPS tracking or real-world delivery integration.

See [the developer guide](docs/guide.md) for payloads, ETA, filters, expiry,
status timings and the cancellation cutoff.
