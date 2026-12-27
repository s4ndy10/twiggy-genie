# Twiggy developer guide

[Project overview](../README.md) · [Architecture](../ARCHITECTURE.md)

## Run locally

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and prepare
PostgreSQL as described below before using any authenticated endpoint. From the repo root:

```sh
uv sync --locked
uv run uvicorn main:app --reload
```

Open [the API docs](http://127.0.0.1:8000/docs) or check the server:

```sh
curl http://127.0.0.1:8000/health
```

`GET /health` returns `{"status":"ok"}` when the app is running. It does not require a database or model credentials.

## Local PostgreSQL

With Docker Compose installed, run these commands before starting the API:

```sh
cp -n .env.example .env
docker compose up -d --wait db
uv run alembic upgrade head
uv run python -m scripts.seed_data
```

The seed command loads the supplied JSON files in place. It inserts or updates 120 restaurants and 3,000 dishes by their original IDs in one transaction. The 40 sample intents are validated but stay in JSON for evaluation.

Run `uv run python -m pytest` after migrating and seeding your local database. API tests use PostgreSQL and roll back each test's changes.

Run `uv run alembic upgrade head` again after pulling new migrations. It applies pending schema changes to the database selected by `DATABASE_URL`.

If the API is already running, restart it to load `.env`. Run `curl http://127.0.0.1:8000/health/db` to check that the API can execute a query. It returns HTTP 200 on success or 503 when PostgreSQL is unavailable.

PostgreSQL 17 listens only on `127.0.0.1:5432`. The example credentials are for local development only. `docker compose down` stops the database and keeps its data in a named volume.

For production, set `DATABASE_URL` to the PostgreSQL connection string from Neon, including its SSL settings.

## Authentication

`POST /api/auth/signup` and `POST /api/auth/login` accept JSON with `email` and `password` (8–128 characters). Both return `{"token":"..."}`. Send it as `Authorization: Bearer <token>` or paste the token into **Authorize** in `/docs`.

- `GET /api/auth/me` returns the signed-in user's ID and email.
- `POST /api/auth/logout` revokes only the current token (HTTP 204).

Sessions expire after 30 days. PostgreSQL stores Argon2id password hashes and SHA-256 digests of random session tokens.

## Profiles and evaluation tokens

Each call creates a fresh user and returns `{"token":"..."}`. Use this token directly as a bearer token; no signup is needed.

```sh
curl -X POST http://127.0.0.1:8000/api/eval/token \
  -H 'Content-Type: application/json' \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

Both regular and evaluation users can read `GET /api/profile` and update individual fields with `PATCH /api/profile` using their bearer token. Set `city` and `diet` (`veg`, `jain`, `eggetarian`, `nonveg`) after signup. The default budget is ₹500. Supply `lat` and `lng` together if known. Changing the address clears stale coordinates, and changing cities clears the previous address unless a new one is supplied.

## Twiggy web app

Start the seeded API on port 8000 as above. In another terminal with Node 22.12+
and npm, run:

```sh
cd frontend
npm ci
npm run dev
```

Open [localhost:5173](http://localhost:5173). The Vite dev server proxies `/api`
to FastAPI. Set `API_URL` before `npm run dev` if the backend uses another port.
`npm run build` type-checks the app and creates `frontend/dist`.

The homepage at `/` introduces Twiggy, with an interactive prompt picker and
ordering FAQ at `/#rules`. Opening Genie, Menu, Orders or Profile starts a
guest session via `/api/eval/token` and keeps the bearer token in
the tab's session storage. In **Profile**, change dietary preferences, delivery
details and budget, or sign in to a separate account. The theme toggle saves
your light/dark preference in the browser. Navigation uses `/genie`, `/menu`,
`/orders`, `/profile` and `/group`; static hosting needs a fallback to `index.html`.

Try **Masala dosa → Add → Review order → Yes, confirm order**. Use **Menu**
to browse without a model key and **Orders** to track or cancel an order.
Active orders refresh every five seconds while the tab is visible. On mobile,
tap the bag to view the cart.

Food photos: Unsplash [dosa](https://images.unsplash.com/photo-1668236543090-82eba5ee5976),
[biryani](https://images.unsplash.com/photo-1589302168068-964664d93dc0) and
[paneer](https://images.unsplash.com/photo-1567188040759-fb8a883dc6d8),
[curry](https://images.unsplash.com/photo-1603894584373-5ac82b2ae398),
[pav bhaji](https://images.unsplash.com/photo-1606491956689-2ea866880c84),
[idli](https://images.unsplash.com/photo-1589301760014-d929f3979dbc),
[thali](https://images.unsplash.com/photo-1546833999-b9f581a1996d),
[fried rice](https://images.unsplash.com/photo-1512058564366-18510be2db19).
See [additional photo credits](../frontend/PHOTOS.md).

### Voice ordering

Set `GROQ_API_KEY` in `.env` and restart FastAPI. On localhost or HTTPS, open
`/genie`, click the microphone, allow microphone access, and say “Search masala
dosa”. Tap **Stop & send** within 30 seconds. Try “Add the first one”, then
“Preview”. After checking the cart, record a separate “Yes” to approve it.
High-value orders still require another approval.

The browser sends the clip to authenticated `POST /api/genie/transcribe`
(WebM, MP4, Ogg or WAV, maximum 4 MB). FastAPI forwards audio to Groq Whisper
for automatic English/Hindi transcription without saving it to disk. The transcript goes
through the same chat endpoint as typed messages. Cancel a recording with ×.

**Listen** under any completed reply uses browser speech synthesis. English
replies request an English voice; Hinglish/Hindi replies request a Hindi voice,
with browser fallback when that voice is unavailable. Recording stops playback.
The reply-language selector can choose English, Hinglish or automatic detection.

Try `masala dosa dikhao` → `pehla wala add karo` → `preview dikhao` → `haan`.
Only a separate exact approval after a preview can place an order. Hindi `हाँ`
and `हां` also work; `nahi` declines. Free-form Hinglish uses the model.

### Shared groups and contextual picks

`GET /api/suggestions` returns India-local-time picks from the eligible catalogue.
It does not modify the cart. If the preferred cuisine has no eligible dishes,
the response explicitly explains its fallback.

Groups use their own basket until host handoff:

| Route | Purpose |
| --- | --- |
| `GET /api/groups` | List your memberships |
| `POST /api/groups` | Create with `title`, `name`, `restaurant_id`, `budget`; returns an invite once |
| `POST /api/groups/join` | Join with `invite` and display `name` |
| `GET /api/groups/{id}` | Member-only basket, captured rules and eligible menu |
| `PUT /api/groups/{id}/items` | Set your `dish_id` quantity (0 removes), with current `version` |
| `POST /api/groups/{id}/checkout` | Host-only handoff with current `version`; requires an empty host cart |

Invite links use `/group#join=...` so the secret is not in the server request
URL. Only a digest is stored. Invitations expire in 24 hours, with up to 20
members. Group changes poll every four seconds. A stale edit returns 409;
refresh rather than replaying it automatically. A group handed to the host
cannot accept further joins or contributions. Normal checkout and second-stage
approval remain required. All captured group restrictions survive handoff.

## Genie chat API

Send one message at a time with the same bearer token. The response contains
`message`, the MCP `tool` called (if any), and its structured `result`.
With `Accept: text/event-stream`, the same POST emits `tool` before the MCP
call, `tool_end` with its outcome, `usage` when a provider reports token counts, `text` for each formatted response line,
then `done` with the JSON reply. A stream failure emits `error`. The server
keeps checkout confirmation IDs out of the stream.

```sh
curl -X POST http://127.0.0.1:8000/api/genie/chat \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"message":"search masala dosa"}'
```

With the Bengaluru evaluation profile above, try `menu R001`, `add D0001`,
`cart`, then `preview`. Only a separate `yes` immediately after a preview
submits it. Above ₹2,000, review the second prompt and reply `yes` again.
Any other message drops the pending approval. Use `track 123` or `cancel 123`
with your actual order number. These commands work without a model key.

For natural-language follow-ups, set `GEMINI_API_KEY` or `GROQ_API_KEY` in `.env`
and restart the API. Gemini (`GEMINI_MODEL=gemini-3.5-flash-lite`) is tried
first. If its key is absent or the provider request fails, Genie uses Groq
(`GROQ_MODEL=openai/gpt-oss-20b`) when configured. Each provider called receives the
message, up to six recent exchanges and the allowed MCP schemas. It can
suggest one action per turn. Python can expand it into a sequence of tool calls.
For example, “Order something spicy under ₹300” can check an empty cart, search,
add a match, then preview it. Provider fallback happens before any cart edit.
Python handles placement and cancellation directly. After viewing or editing a
single-item cart, “make that two” sets the quantity to two. For multiple items,
use `set D0001 2` with the desired dish ID.
Conversation history and pending approvals persist in PostgreSQL per bearer
session. Transaction-scoped locks coordinate turns across workers.
`GET /api/genie/history` restores the latest 20 display exchanges after reload;
the model receives up to six recent exchanges. Logout deletes the session's
chat state. See [deployment](deployment.md) for Vercel/Neon configuration.

## Catalogue

Use the bearer token with both endpoints:

```sh
curl -H "Authorization: Bearer $TOKEN" \
  'http://127.0.0.1:8000/api/restaurants?diet=veg&min_spice=4&max_price=300&max_eta=30'
curl -H "Authorization: Bearer $TOKEN" \
  http://127.0.0.1:8000/api/restaurants/R001/menu
```

Search returns open restaurants in the user's city with matching dishes. Other filters: `q` (restaurant or dish name), `cuisine`, `min_rating` (restaurant), `max_spice`, repeated `allergens`, `open_only=false` and `sort_by=rating|price|eta`. Price and ETA limits are inclusive per dish. Menus show closed restaurants with `is_open=false`. Both endpoints enforce the profile's diet, allergens and budget. Unverifiable allergens return HTTP 422.

Known dish terms in `q` match dish names only, not unrelated dishes at a
similarly named restaurant. If that dish is unavailable in the selected city
or excluded by the profile/budget, search returns no matches. Search a full
restaurant name to browse that restaurant. Guest and registered users follow
the same search rules; guests initially use Bengaluru, vegetarian and ₹500.

ETA is preparation time plus `ceil(distance_km × 60 / 25)` minutes, using Haversine distance from the restaurant to the profile coordinates. If coordinates are missing, the fixed city centres in `twiggy/catalogue.py` are used.

## Cart

Use a bearer token for every request. Each endpoint returns the updated cart with its version, total in rupees, effective budget, ETA and any issue caused by a profile change.

| Request | Behaviour |
| --- | --- |
| `GET /api/cart` | Read your cart |
| `POST /api/cart/items` | Add `{"dish_id":"D0001","quantity":1}`; repeated additions increase quantity |
| `POST /api/cart/items` | Swap a whole line with `{"replace_dish_id":"D0001","dish_id":"D0004","quantity":2}` |
| `PATCH /api/cart/items/D0004` | Set an absolute quantity with `{"quantity":1}` |
| `DELETE /api/cart/items/D0004` | Remove a line |
| `DELETE /api/cart` | Empty the cart |

Add and update requests accept an optional `max_total` to tighten the profile budget until the cart is emptied. Rejected edits leave the original cart intact. Clear the cart before switching restaurants. ETA uses the longest dish preparation time plus one trip.

## Checkout

1. `POST /api/orders/preview` with the user's bearer token. Show the returned cart, total, ETA and delivery location to the user.
2. Wait for explicit approval. Send `POST /api/orders` with the same bearer token and `{"confirmation_id":"<id from preview>"}`.
3. Above ₹2,000 the first approval returns `reconfirmation_required` with a new ID. No order exists yet. Show the amount again, wait for a second approval, then submit the new ID. Only `PLACED` with an `order_id` means success.

Each ID belongs to one user, expires in five minutes and works once. Cart or profile edits invalidate the preview. Checkout rechecks catalogue prices, availability, diet, allergens and budget. On HTTP 409, read the error and resolve the conflict before previewing again.

## Tracking and cancellation

`GET /api/orders` lists your orders newest first. `GET /api/orders/{order_id}` returns one order, including the original items, prices, ETA and current status. Other users' order IDs return HTTP 404.

For demos, the simulator calculates status from elapsed time since placement: `PLACED` at 0 seconds, `ACCEPTED` at 15, `PREPARING` at 30, `OUT_FOR_DELIVERY` at 60 and `DELIVERED` at 90. The quoted ETA is the original delivery estimate in minutes, separate from this accelerated timeline.

`POST /api/orders/{order_id}/cancel` is allowed only during `PLACED` and `ACCEPTED`. Cancellation is permanent. Late or repeated cancellations return HTTP 409.

## MCP connection

Start the API with `uv run uvicorn main:app --reload`. In MCP Inspector, select **Streamable HTTP**, enter `http://127.0.0.1:8000/mcp` and set `Authorization: Bearer <token>` using a fresh token from `POST /api/eval/token` above. Send this header on every request. Missing, expired or revoked tokens return HTTP 401.

For deployment, set `PUBLIC_API_URL` to the public HTTPS backend origin so the SDK accepts its host and origin. See the [container guide](deployment.md).

### Catalogue tools

Try these arguments in Inspector with the Bengaluru evaluation profile above:

| Tool | Arguments | Result |
| --- | --- | --- |
| `search_restaurants` | `{"q":"masala dosa","min_spice":4,"max_price":343,"max_eta":30}` | Matching restaurants and up to three eligible dishes each, plus `total_matches` |
| `get_menu` | `{"restaurant_id":"R001"}` | Full profile-compatible menu, including prices and ETA |

Search accepts the catalogue filters above and `limit` (default 5, maximum 20 restaurants). Pass extra allergen exclusions as a list, e.g. `{"allergens":["dairy","tree_nut"]}`. The menu uses the saved profile; additional search filters apply only to that search.

### Cart tools

`view_cart` takes `{}`. `add_to_cart` returns the same cart structure after each edit. Try this sequence with a Bengaluru vegetarian profile and a budget of at least ₹700:

| Action | `add_to_cart` arguments |
| --- | --- |
| Add one | `{"dish_id":"D0001","max_total":700}` |
| Make it two | `{"dish_id":"D0001","operation":"set","quantity":2}` |
| Swap both for two of another dish | `{"dish_id":"D0004","operation":"replace","replace_dish_id":"D0001","quantity":2}` |
| Remove the line | `{"dish_id":"D0004","operation":"remove"}` |

The default operation is `add`, which increments the quantity. Check `view_cart` before retrying an addition if the connection drops. A rejected swap keeps the original line.

### Order tools

| Tool | Arguments | Result |
| --- | --- | --- |
| `preview_order` | `{}` | Cart, delivery details, five-minute `confirmation_id` and expiry |
| `place_order` | `{"confirmation_id":"<id from preview>"}` | `PLACED` with an `order_id`, or `reconfirmation_required` with a new ID |
| `track_order` | `{"order_id":123}` | Current status, items, total and `can_cancel` |
| `cancel_order` | `{"order_id":123}` | `CANCELLED` if still eligible |

Use the actual returned IDs and the same bearer token throughout. The client must show the preview and wait for a new user approval before each `place_order` call. Above ₹2,000, the first approval consumes the original ID without placing an order. Ask again before using the replacement ID. Never automatically confirm or cancel.
