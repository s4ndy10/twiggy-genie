# Reference repository comparison

Compared on 2026-12-27 against
[`dpgaharwal/twiggy-genie`](https://github.com/dpgaharwal/twiggy-genie)
at commit `23e099d592f851ce676401f5ad6e66b79259289f`.
This is a source/contract comparison plus verification of this app; the
reference deployment was not exercised and its metrics were not reproduced.

## Core coverage

| Area | Current implementation and evidence | Difference from reference |
| --- | --- | --- |
| M1 identity/profile/isolation | `twiggy/auth.py`, `profiles.py`; auth/profile tests | Revocable opaque bearer tokens and Argon2id, rather than JWT/bcrypt; profile is `/api/profile` |
| M2 dataset/catalogue | `scripts/seed_data.py`, `twiggy/catalogue.py`; seed/catalogue tests | Same 120/3,000 stable IDs; city comes from profile, eligible menu items are filtered rather than marked `allowed` |
| M2 search/ETA | Cuisine, diet, allergens, price, rating, spice, ETA, availability and sorting | Query names differ; 25 km/h rather than 18 km/h travel assumption |
| M2 cart | `twiggy/cart.py`; cart tests | Adds atomic replacement, versioning and enforced per-cart budget ceiling |
| M2 orders | `twiggy/orders.py`; order tests | Accelerated 90-second lifecycle; cancel only in PLACED/ACCEPTED, rather than until dispatch; no separate order-event history response |
| M3 MCP | `twiggy_mcp/`; official-client tests and container HTTP smoke | Same eight tool names and bearer authentication; payloads are not drop-in replacements |
| M3 confirmation | User ownership, expiry, snapshot/version checks, single use and atomic checkout | Five-minute rather than ten-minute expiry; fresh second-stage ID above ₹2,000 |
| M4 agent | `twiggy/genie.py`; chat, edit, fallback, streaming and approval tests | Deterministic orchestration around a model-selected action; explicit placement/cancellation never delegated to model |
| M4 UI | `frontend/src/`; TypeScript/Vite production build | Separate Menu/Orders/Profile views, responsive cart and themes |
| M5 guardrails | `guardrails.py`, `profiles.py`, cart/order checks | Dataset-tag-based checks; unknown allergens fail closed. Reference also uses dish-name heuristics and more aliases |
| M5 untrusted catalogue | Descriptions omitted from API/model results | Reference sanitizes description text; this app excludes it |
| M6 evaluations | `scripts/run_evals.py`, saved 40-intent artifact and fresh run | Implemented, but fresh success rate is lower; see below |

**Conclusion:** the core feature categories are implemented and the local
regression suite passes. This is not exact API or behavior parity, nor a
claim that every natural-language intent succeeds. The reference exposes a
standalone restaurant-detail route and different SSE event names; clients
should use this app's OpenAPI schema and developer guide.

Additional differences: this app totals dish line prices without the
reference's separate delivery-fee breakdown, and uses the dataset's
`jain_friendly` flag rather than inspecting dish names for root vegetables.
Availability follows `is_open`; opening-hour text is not a live scheduler.

## Optional features

- **Voice:** implemented through authenticated Groq Whisper transcription;
  mocked-provider validation tests pass. Real microphone interaction still
  needs verification on the final HTTPS deployment.
- **Tracking:** UI polls active orders every five seconds when visible; this
  is not push delivery into chat.
- **Preference memory:** saved profile preferences exist; learning preferences
  from past orders does not.
- **Hinglish/group ordering:** no dedicated implementation.

## Verification

Executed locally on 2026-12-27:

- `uv run --locked alembic upgrade head`
- `uv run --locked python -m scripts.seed_data`: 120 restaurants, 3,000 dishes,
  40 validated intents.
- `uv run --locked python -m pytest -q`: **69 passed**.
- `npm run build` in `frontend`: passed.
- `docker build -t twiggy-genie:submission .`: passed.
- `scripts.smoke_mcp` against the running release container: database,
  anonymous rejection, eight typed tools, seeded menu and token revocation passed.
- `/`, `/genie`, `/menu`, `/orders`, `/profile` and `/health/db`: HTTP 200
  with expected HTML/JSON content.

These HTTP checks are not a browser interaction or accessibility audit.

## Evaluation evidence

The pre-existing `docs/eval-results.json` records **34/40**, zero detected
violations, 2.525 average tool calls, median 3.6195 s, p95 4.823 s,
43,580 input tokens, 827 output tokens, estimated $0.0151415 total.
Its run date and environment were not recorded, so it is historical evidence.

The fresh release-container run against `http://127.0.0.1:8020` completed all
40 cases on 2026-12-27:

| Metric | Measured value |
| --- | --- |
| Success | 25/40 (62.5%) |
| Detected constraint violations | 0 |
| Average tool calls | 1.85 |
| Median / p95 latency | 0.9705 s / 2.266 s |
| Input / output tokens | 33,055 / 2,461 |
| Estimated total cost | $0.01038732 |

Failed outcomes:

- No match: 2, 5, 15, 20, 34.
- Restaurant unavailable: 6.
- No actionable reply: 23, 29, 31, 33, 35, 36, 37, 38, 40.

Separate diagnostic retries reproduced “Genie couldn't reach the model” for
23 and 31, while 2 returned matching dishes. This establishes provider
unavailability and variability, but does not establish the cause of every
failure. Do not attribute all misses to quota or claim a perfect pass.

The evaluator checks selected outcomes and constraints; it does not prove
full semantic correctness. Its allergen comparison uses literal dataset tags,
and some intent checks are phrase-specific. Provider failures count as
unsuccessful tasks and lower measured latency. Cost is an estimate from the
runner's illustrative per-model prices.

Before submission, run the same suite against the public deployment, retain
the results, and investigate remaining failed cases.
