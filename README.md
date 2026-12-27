# Twiggy Genie

Food ordering through a web assistant or any compatible MCP client. Browse
120 restaurants and 3,000 dishes across six Indian cities, build a
profile-compatible cart, review it, and explicitly confirm before ordering.

**Repository:** [s4ndy10/twiggy-genie](https://github.com/s4ndy10/twiggy-genie)

**Live demo:** pending deployment. Orders and delivery progress are simulated.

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

See the [reference-repository comparison](docs/comparison.md) for coverage,
intentional differences and remaining gaps.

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
and pending chat approvals are process-local; use **one worker and one
replica**. Users, carts, confirmation records and orders persist in PostgreSQL.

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

Release preparation on 2026-12-27: **69 tests passed**, production frontend
and Docker builds passed, and the container's HTTP/MCP smoke test passed.

| Agent evaluation | Success | Detected violations |
| --- | --- | --- |
| Previously saved run ([raw results](docs/eval-results.json)) | 34/40 (85%) | 0 |
| Fresh local-container run, 2026-12-27 | 25/40 (62.5%) | 0 |

The fresh run averaged 1.85 tool calls, median 0.9705 s and p95 2.266 s
per intent; estimated token cost was $0.01039 total. Fast failures are
included in latency. These are local measurements, not deployed-service
benchmarks. Costs use illustrative rates, not billing data. Provider
unavailability was reproduced in follow-up checks; failures also include
empty searches. Zero detected violations is limited to the evaluator's checks.

Reproduce against a running service (creates disposable users and demo orders):

```sh
uv run --locked python -m scripts.run_evals \
  --base-url http://127.0.0.1:8000 --limit 40 \
  --output /tmp/twiggy-eval-results.json
```

[Evaluation notes and limitations](docs/comparison.md#evaluation-evidence)

## Deployment and submission

The root Dockerfile serves the frontend, API and MCP endpoint together.
For Vercel, host the frontend there and proxy `/api/*` to a persistent
FastAPI container. The current process-local chat state needs migration
before a reliable all-Vercel serverless deployment.

[Deployment instructions](docs/deployment.md) · [Submission checklist](docs/submission.md)

Remaining work: provision the public host/database, verify the public
checkout and MCP flows, rerun model evaluations, and record the live URL.
Preference learning from order history, group orders and dedicated Hinglish
support are not implemented. Tracking refreshes by polling, not server push.

## Data and AI assistance

The supplied Twiggy dataset is kept under
`1797832421911-twiggy_genie_v1/twiggy_genie_v1/` with original IDs.
[Photo credits](frontend/PHOTOS.md).

Development used an AI coding assistant for implementation, tests and
documentation. Runtime models choose proposed actions; commerce validation
and confirmation rules live in code. See `twiggy/genie.py` for the agent
prompt and orchestration.
