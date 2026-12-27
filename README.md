# Twiggy Genie

Food ordering through a web assistant or any compatible MCP client. Browse
120 restaurants and 3,000 dishes across six Indian cities, build a
profile-compatible cart, review it, and explicitly confirm before ordering.

**Repository:** [s4ndy10/twiggy-genie](https://github.com/s4ndy10/twiggy-genie)

**Live demo:** [twiggy-genie-pi-navy.vercel.app](https://twiggy-genie-pi-navy.vercel.app)

Orders and delivery progress are simulated.

![Twiggy web app](docs/twiggy.jpg)

## What works

- **Commerce:** signup/login/logout, guest evaluation tokens, editable profiles,
  dietary and allergen filters, price/rating/spice/ETA search, per-user carts,
  quantity changes, atomic swaps, order history, tracking and cancellation.
- **MCP:** eight typed tools at `/mcp`, authenticated with the same bearer
  tokens as the API. Genie calls these tools through an MCP client.
- **Genie:** multi-turn chat, clarification of ambiguous edits, streamed tool
  activity, live cart, explicit checkout approval and Gemini → Groq fallback.
- **Web app:** responsive Home, Genie, Menu, Orders and Profile pages,
  light/dark themes, five-second active-order refresh and voice input via
  Groq Whisper.
- **Enforced rules:** profile isolation, diet/allergen/budget checks, closed
  restaurant rejection, expiring single-use previews, and a separate second
  approval above ₹2,000. Restaurant descriptions never enter model context.

## Quick start

Requires Python 3.12, [uv](https://docs.astral.sh/uv/), Docker Compose, and
Node 22.12+ with npm.

```sh
cp -n .env.example .env
uv sync --locked
docker compose up -d --wait db
uv run --locked alembic upgrade head
uv run --locked python -m scripts.seed_data
uv run --locked uvicorn main:app --reload
```

In another terminal:

```sh
cd frontend
npm ci
npm run dev
```

Open **http://localhost:5173**; API docs are at **http://127.0.0.1:8000/docs**.
Set `GEMINI_API_KEY` and/or `GROQ_API_KEY` in `.env` for natural-language
chat. Voice requires Groq. Menu browsing and explicit commands such as
`search masala dosa`, `add D0001`, `cart` and `preview` work without model keys.

### Two-minute walkthrough

1. Open **Profile** and choose Bengaluru, vegetarian, budget ₹500.
2. Open **Genie** and type `search masala dosa`.
3. Select **Add**, then **Review order**.
4. Check items, total and delivery details; select **Yes, confirm order**.
5. Open **Orders** to watch the simulated status advance. Cancellation is
   available only while `PLACED` or `ACCEPTED`.

For voice, use the microphone on localhost or HTTPS, then **Stop & send**.
An approval must still be a separate turn after the preview.

## Architecture

```text
React ── HTTP/SSE ── FastAPI / Genie ── MCP client ── /mcp
                         │                           │
                    Gemini / Groq              Commerce API
                                                     │
                                                 PostgreSQL
```

The model proposes actions; Python validates and executes them. Placement
and cancellation are excluded from the model's tool choices. Chat context
and pending chat approvals persist in PostgreSQL, together with users, carts,
confirmation records and orders. Transaction-scoped database locks serialize
turns across workers; the latest 20 chat exchanges reload in the browser.

[Architecture](ARCHITECTURE.md) · [API and developer guide](docs/guide.md)

## Connect an MCP client

Mint a disposable user:

```sh
curl -s http://127.0.0.1:8000/api/eval/token \
  -H 'Content-Type: application/json' \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

Connect using **Streamable HTTP** to `http://127.0.0.1:8000/mcp` with
`Authorization: Bearer <returned token>` on every request.

| Tool | Purpose |
| --- | --- |
| `search_restaurants` | Search eligible dishes and restaurants |
| `get_menu` | Read a profile-compatible menu |
| `add_to_cart` | Add, set quantity, remove or replace a line |
| `view_cart` | Read items, total and ETA |
| `preview_order` | Obtain a user-bound, five-minute confirmation |
| `place_order` | Consume the confirmation after user approval |
| `track_order` | Read your order's current status |
| `cancel_order` | Cancel within the permitted window |

External clients must show the preview and collect fresh consent before
placement, including the second approval for high-value orders.

## Verification and evaluations

```sh
uv run --locked python -m pytest -q
cd frontend
npm run build
```

Release verification on 2026-12-27: **79 tests passed**, production frontend
and Vercel builds passed. Public HTTP/MCP, streaming checkout, high-value
second approval, restored chat history, cancellation and logout checks passed.

| Agent evaluation | Success | Detected violations |
| --- | --- | --- |
| Previously saved run ([raw results](docs/eval-results.json)) | 34/40 (85%) | 0 |
| Fresh local-container run, 2026-12-27 | 25/40 (62.5%) | 0 |
| Deployment baseline, Vercel + Neon, 2026-12-27 ([results](docs/deployed-eval-results.json)) | 33/40 (82.5%) | 0 |

The live run averaged 2.45 tool calls, median 2.8065 s and p95 4.327 s
per intent; estimated token cost was $0.01466 total. Seven cases returned
no matches or an unavailable restaurant. These remain unsuccessful tasks,
not claimed passes. Costs use illustrative rates, not billing data.
Zero detected violations is limited to the evaluator's checks.

Search regression coverage also verifies that food queries cannot return
unrelated dishes from similarly named restaurants, and that guest and
registered profiles receive equivalent results. The synthetic catalogue
does not include every cuisine in every city; unavailable dishes return no
matches rather than unrelated alternatives.

Reproduce against a running service (creates disposable users and demo orders):

```sh
uv run --locked python -m scripts.run_evals \
  --base-url https://twiggy-genie-pi-navy.vercel.app --limit 40 \
  --output /tmp/twiggy-eval-results.json
```

## Deployment and submission

Vercel serves the frontend, FastAPI and MCP endpoint in one deployment.
Neon hosts PostgreSQL. Chat state survives function restarts and is shared
across instances. The root Dockerfile remains available for local rehearsal.

[Deployment instructions](docs/deployment.md) · [Submission checklist](docs/submission.md)

Preference learning from order history, group orders and dedicated Hinglish
support are not implemented. Tracking refreshes by polling, not server push.
Vercel and Neon can have cold starts; persisted chat state survives them.

## Data

The supplied Twiggy dataset is kept under
`1797832421911-twiggy_genie_v1/twiggy_genie_v1/` with original IDs.
[Photo credits](frontend/PHOTOS.md).
