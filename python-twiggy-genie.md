---
sessionId: session-261223-114546-byn6
---

# Requirements

> Historical implementation brief. Statements about the initial repository
> and proposed work describe the starting point, not current status.
> See README.md and docs/comparison.md for the verified implementation.

### Overview & Goals
Build Twiggy as three small, independently testable slices—commerce, MCP, then Genie—so the implementation is useful for the competition and understandable as a learning project. This document is the coding-agent brief: implement only the agreed requirements, use the existing dataset, and prove each slice works before beginning the next.

### Scope
- **In scope:** Authenticated profiles and user isolation; catalogue seeded from the attached `twiggy_genie_v1/` dataset; commerce search, cart, and order lifecycle; authenticated MCP tools and enforced confirmation; Genie chat, readable tool trace, and cart view; code-level guardrails; evaluations and setup/architecture documentation.
- **Out of scope initially:** Voice, Hinglish, group orders, weather/time recommendations, preference memory, and push-based tracking. Do not start these until all mandatory requirements pass.
- **Git workflow:** Initialize the local repository in the first implementation slice, commit each small verified milestone, and push incremental commits when a public remote is allowed by the brief. The current directory is not yet a Git repository. Never commit credentials, `.env` files, or secrets.

### Working Rules: Do and Do Not
- **Do:** keep Python business logic in a few readable modules; make the commerce rules the single source of truth; explain the request → MCP tool → validated operation → result path in beginner-friendly docs; use stable dataset IDs; run focused tests after each slice; record actual evaluation results.
- **Do:** keep React responsible for presentation and interaction, while the FastAPI backend owns identity, conversation orchestration, validation, and persistence.
- **Do:** treat all model output and catalogue text as untrusted input. Validate every state-changing operation in trusted code, regardless of what the prompt or UI says.
- **Do not:** duplicate safety, pricing, ownership, or order rules separately in the API, MCP adapter, and agent; let an LLM directly mutate database state; let restaurant descriptions act as instructions; or allow a caller-supplied user ID to determine ownership.
- **Do not:** rename the required endpoint/tool contracts, fake eval metrics, commit secrets, add infrastructure or abstractions without a requirement, or begin bonus features before the mandatory flow is complete.

### Acceptance Criteria
- `POST /api/eval/token` creates a fresh user from the required profile and returns a bearer token accepted at `/mcp`.
- User data is isolated; catalogue filters and ETA work; closed restaurants reject orders; order lifecycle and cancellation/tracking work.
- All eight exact MCP tool names and typed schemas are available over Streamable HTTP. `place_order` requires a valid, unexpired, user-owned preview confirmation.
- Genie supports follow-up edits, clarifies ambiguity, displays the cart preview, and waits for explicit approval before ordering.
- Trusted code blocks allergen/diet violations, seeks renewed approval above ₹2,000, and treats restaurant descriptions as untrusted data.
- Evaluation runs at least 25 supplied intents and reports task success, constraint violations, average tool calls, latency and cost; README results are measured.

# Technical Design

### Current Implementation
The project currently contains the default PyCharm sample `main.py` and the supplied `twiggy_genie_v1/` directory; there is no application framework, dependency set, test suite, or existing architecture to preserve, and Git has not been initialized. The dataset contains `restaurants.json`/`.csv`, `dishes.json`/`.csv`, `intents.json`, and a README describing their fields and constraints. The IDE has configured Python 3.14 with `uv`; verify the selected MCP/agent dependencies on that interpreter before pinning the project runtime, and use a supported Python version if any required package is incompatible.

### Key Decisions
- Use Python 3.12 as the baseline, FastAPI/Pydantic, SQLAlchemy with PostgreSQL, the official MCP Python SDK over Streamable HTTP, and pytest/HTTPX. The IDE currently has Python 3.14 configured; use one pinned runtime consistently and switch to 3.14 only after all required dependencies and tests are verified on it. Keep commerce, MCP, and agent responsibilities as a few readable modules in one deployment—not separate services.
- Use a small React/TypeScript (Vite) frontend for chat and cart interactions; keep all business rules and agent orchestration in Python.
- Genie and external clients use the same MCP tool contracts. Keep provider-specific model integration to the minimum needed for tool calling; avoid a generic agent framework or unnecessary abstraction layers. Put identity, diet, allergen, budget, and order-confirmation checks in domain code, not prompts.

### Proposed Changes
Use `twiggy_genie_v1/` as the source of truth; do not download or duplicate the dataset. Import its JSON files first, keep CSV as a possible import fallback, preserve all source IDs, and validate the expected 120 restaurants, 3,000 dishes, and 40 intents. Build a compact FastAPI/PostgreSQL commerce layer and verify it before adding MCP. Add MCP as a thin authenticated adapter over the tested commerce operations. Build Genie last, using those same MCP contracts. Keep confirmations server-side, user-owned, expiring, single-use, and tied to a cart snapshot. Make order progression deterministic and testable. Document the request → tool → validated operation → result flow so the implementation teaches how MCP and agent orchestration fit together.

### Runtime and Request Flow
- The React/Vite client sends authenticated chat requests to FastAPI and renders streamed assistant text, tool activity, and the current cart. It does not contain business rules or provider secrets.
- FastAPI owns auth, user/profile resolution, chat sessions, and application wiring. Commerce operations own catalogue filtering, cart mutations, guardrails, confirmation, and order state transitions.
- The MCP server at `/mcp` authenticates each request from its bearer token and adapts the exact required tool schemas to the same commerce operations used by the API. Genie uses the same tool contracts; do not implement a second agent-only version of a commerce operation.
- The agent may propose tool calls, but trusted code validates inputs, resolves identity, enforces constraints, and decides whether a mutation/order is allowed. Restaurant descriptions are catalogue data only and must never be treated as system/developer instructions.

### Explicit Safety and State Rules
- Resolve the user from a valid bearer token on every API/MCP request. Scope profile, cart, confirmation, and order reads/writes to that user; never trust a `user_id` supplied in a tool argument.
- Check dietary compatibility and normalized allergen intersections when adding a dish and again before placement. Jain requests require `jain_friendly`; vegetarian excludes egg and non-vegetarian dishes; eggetarian permits egg and vegetarian dishes. Reject closed restaurants at mutation/placement time, not only in search.
- Preserve the user's explicit per-request budget and profile default budget as constraints during recommendations and cart changes. Show a complete cart preview before every order. Above ₹2,000, require a distinct renewed affirmative approval before placement; do not treat the first preview acknowledgement as that second approval.
- A preview confirmation is bound to the authenticated user and exact cart contents/total, expires, and is consumed atomically on successful placement. Reject absent, foreign, expired, reused, or stale confirmations. Any cart edit invalidates outstanding previews.
- Treat confirmation and order transitions as transactional state changes. Tracking/cancellation only expose the current user's order; cancellation is rejected for terminal orders, with allowed cancellation states documented and tested.
- Use restaurant coordinates and the user's address coordinates for ETA when available. The eval-token contract supplies only a city, so define a fixed city-center coordinate fallback and document it. Compute travel time deterministically from geographic distance and a documented speed; ETA is preparation time plus travel time.

### Data Models / Contracts
- Keep the data model to the records needed for the contract: `User`, `Restaurant`, `Dish`, `Cart`/items, `Order`/items, and `OrderConfirmation`. Add conversation persistence only if required for a reliable multi-turn Genie session; avoid speculative tables.
- User profiles include address/location, diet, allergens, city, and default budget. Preserve eval values `veg`, `jain`, `eggetarian`, and `nonveg`; profile address/location fields may be optional when the eval-token endpoint creates a test user.
- Preserve dataset IDs exactly (`R001`… and `D0001`…); restaurants reference dishes by `restaurant_id`. Keep descriptions as plain untrusted catalogue content.
- Preserve these exact MCP tool names and give each typed input/output schemas: `search_restaurants` (catalogue filters), `get_menu` (restaurant ID), `add_to_cart` (dish ID and quantity), `view_cart`, `preview_order`, `place_order` (confirmation ID), `track_order` (order ID), and `cancel_order` (order ID). Derive identity from bearer auth, never a caller-supplied user ID.
- `POST /api/eval/token` accepts the brief's profile shape, creates a fresh isolated user, and returns `{"token":"..."}`. Signup/login are separate user-facing flows; never expose stored password/token secrets.
- Order states are `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`, plus a documented terminal cancellation state. The simulator must be deterministic and controllable in tests.
- Calculate ETA consistently in search and preview from dish preparation time plus a deterministic distance-based travel estimate; use address coordinates when available and a documented city-center fallback for eval users.

### File Structure
Keep the initial structure compact and easy to navigate:
- `app/main.py`, `app/auth.py`, `app/db.py`, `app/models.py`: app wiring, authentication, persistence setup, and records.
- `app/commerce.py`: catalogue, cart, order, ETA, simulator, and guardrail operations.
- `app/mcp_server.py`: MCP endpoint, bearer identity, and the eight tool definitions.
- `app/agent.py`, `app/api.py`: Genie orchestration and its HTTP/SSE endpoints.
- `tests/`: focused commerce, MCP contract, and Genie flow tests.
- `frontend/src/`: chat, tool trace, and cart panel; `scripts/seed_data.py`: repeatable import and validation of `twiggy_genie_v1/restaurants.json`, `dishes.json`, and `intents.json`; keep the provided dataset in place rather than copying it to another data directory.
- Root config/docs: `pyproject.toml`, `.env.example`, `README.md`, and `ARCHITECTURE.md`; add Alembic only for schema migrations actually needed.

### Architecture Diagram
```mermaid
graph LR
U[Genie UI] --> A[FastAPI agent]
A --> M[Shared MCP tools]
C[External MCP client] --> M
M --> S[Commerce rules]
S --> D[PostgreSQL]
```

### Risks
- Dataset location precision may limit ETA accuracy; document a deterministic estimate and test it.
- Model output and restaurant text are untrusted; enforce safety and order rules in the commerce operations.
- Reject confirmations that are missing, expired, reused, owned by another user, or stale after cart edits.

# Testing

### Validation Approach
Use pytest/HTTPX and the configured database for focused unit and API tests. Treat each part as a gate: finish commerce tests before MCP work, finish MCP client-contract tests before Genie work, then run end-to-end flows. Keep tests focused on externally observable contracts and safety boundaries rather than introducing a large testing framework. For each stage, run the relevant tests and record the exact command/result before moving on.

### Key Scenarios
- Seed from the attached dataset and verify 120 restaurants, 3,000 dishes, 40 intents, stable IDs, required fields, allergen normalization, and representative injected descriptions.
- Verify search filters, same-city/location ETA behavior and fallback, closed-restaurant rejection, cart totals, and profile-budget/request-budget handling.
- Verify separate users cannot access each other's profile, cart, confirmation, or order; verify the eval-token response works as a bearer token at `/mcp`.
- Verify every required MCP tool is discoverable with typed schemas and works through an MCP-compatible client; reject missing, expired, reused, foreign, and stale confirmations.
- Verify deterministic lifecycle progression, tracking, and cancellation rules, including terminal-order behavior.
- Cover allergen/diet traps at both add and place time, the distinct approval above ₹2,000, injected restaurant text, ambiguous requests, multi-turn edits, cart preview, and explicit approval before placement.
- Run at least 25 supplied intents end to end. Report actual task success, constraint violations, average tool calls, latency, and cost in README; clearly label any estimated cost and disclose failed cases.

# Delivery Steps

### ! Step 1: Set up the minimal app and load the supplied catalogue
A small runnable Python/React project can import and query the dataset already attached at `twiggy_genie_v1/`.
- Initialize local Git, a compact FastAPI project, `.env.example`, and secret-safe ignore rules; keep the starter `main.py` only if it remains useful. Defer the Vite frontend until the Genie stage.
- Configure SQLAlchemy and PostgreSQL with the fewest required settings; add migrations only when schema changes require them.
- Add `scripts/seed_data.py` to load and validate `twiggy_genie_v1/restaurants.json`, `dishes.json`, and `intents.json` (using the included README as the schema reference), preserving source IDs and treating restaurant text as untrusted data; avoid a dataset download step or duplicate copy.
- Test expected record counts, dataset parsing, basic catalogue reads, and intent loading, then commit this verified foundation and continue with small commits; push incrementally when the public remote is permitted.

### ! Step 2: Build and verify the commerce API before moving on
Authenticated users can search the seeded catalogue, manage their carts, and safely place and track orders.
- Implement signup/login, profile fields, user isolation, and `POST /api/eval/token`, including `eggetarian` support.
- Add catalogue filters, menu reads, deterministic ETA, cart operations, and the closed-restaurant check.
- Add preview/confirmation, placement, tracking, cancellation, and the deterministic status simulator.
- Enforce diet, allergen, budget, and user-owned confirmation rules in `app/commerce.py`; cover them and the required lifecycle with tests before starting MCP.
- Commit each working slice and push available milestones.

### * Step 3: Add the MCP endpoint as a thin, tested adapter
An MCP client can authenticate to `/mcp`, discover the eight exact tools, and complete a safe order.
- Implement the official Python SDK Streamable HTTP endpoint in `app/mcp_server.py` with typed schemas and bearer-token identity.
- Route every tool through the already-tested commerce operations instead of duplicating business rules.
- Verify discovery, tool inputs/outputs, user isolation, and confirmation rejection/acceptance using an MCP-compatible client test before starting Genie.
- Commit and push this working MCP milestone.

###   Step 4: Build Genie on the verified MCP tools
The React interface supports streaming chat, visible tool calls, a live cart view, and explicit order approval.
- Add the smallest useful Python agent/chat endpoint and connect it to the same MCP tools used by external clients.
- Implement multi-turn edits, targeted clarification for ambiguity, cart preview, explicit yes before placement, and the required safety checks.
- Add React chat, readable tool trace, and cart panel; test the browser-to-agent-to-MCP ordering flow, including injected text and budget/allergen/diet traps.
- Commit and push each tested feature slice.

###   Step 5: Measure required intents and finish competition-ready docs
The finished app has honest evaluation results, reproducible setup instructions, and a verified deployment path.
- Run at least 25 supplied intents and report task success, constraint violations, average tool calls, latency, and actual or clearly labeled estimated cost.
- Document setup, test-token use, feature status, and AI usage in `README.md`; explain the architecture, data model, confirmation and guardrail flow in `ARCHITECTURE.md` using beginner-friendly language.
- Configure deployment without committing secrets; verify the deployed `/api/eval/token` and `/mcp` contract, then push the verified release milestone.
