# Vercel + Neon deployment

**Live:** https://twiggy-genie-pi-navy.vercel.app

One Vercel project serves React, FastAPI and the authenticated Streamable
HTTP MCP endpoint. Neon hosts PostgreSQL in Singapore; Vercel functions
are configured for `sin1`. No Render service is required.

## Database setup

Create a Neon project and copy the pooled PostgreSQL connection string into
`DATABASE_URL` in the local `.env`. Preserve Neon's SSL parameters.

```sh
uv sync --locked
uv run --locked alembic upgrade head
uv run --locked python -m scripts.seed_data
```

Run migrations before deploying code that needs them. Seeding upserts 120
restaurants and 3,000 dishes and preserves users and orders. Run tests against
a separate local database or a Neon test branch, not the production database.

## Vercel configuration

- Import this repository with root directory `.` and framework **FastAPI**.
- `pyproject.toml` specifies `main:app` and builds the Vite frontend.
- `vercel.json` sets Singapore execution and a 120-second function limit.
- `.vercelignore` excludes local credentials, dependencies, tests and datasets.
  The dataset is seeded into Neon before deployment.
- Set `DATABASE_URL`, `GEMINI_API_KEY` and `GROQ_API_KEY` as production secrets.
  Optional model overrides: `GEMINI_MODEL` and `GROQ_MODEL`.
- MCP accepts the exact production/deployment hosts supplied by Vercel.
  Set `PUBLIC_API_URL` explicitly when using a custom domain.
- Preview environments need their own database and credentials; production
  secrets are not automatically copied into previews.

```sh
vercel login
vercel link
vercel deploy --prod
```

The production alias is publicly accessible; judges do not need a Vercel
account. Deployment-specific preview URLs may require Vercel authentication.

## Persistent chat and concurrency

Conversation state is stored in `chat_states`, keyed by the authenticated
session's token digest. It contains recent model context, selected dish IDs,
quantity/budget context, the pending approval reference, and the latest 20
display exchanges. `GET /api/genie/history` restores the display after reload.

A transaction-scoped PostgreSQL advisory lock serializes turns for each
session across function instances. A competing turn returns HTTP 409.
The lock is compatible with Neon's transaction pooler and releases on
commit/rollback or database connection loss. A 90-second turn timeout and
100-second idle transaction timeout bound abandoned work. Connection pools
are limited per instance.

State commits before the final stream `done` event. Logout deletes the
session's chat state. Browser authentication remains tab-scoped in
`sessionStorage`; closing the tab loses guest access unless the token was
retained. A new login creates a separate conversation.

If a request is interrupted after a commerce operation commits, inspect the
cart or orders before retrying. Cart additions are not automatically retried.
Database confirmations remain single-use even if an HTTP response is lost.
Vercel and Neon can still have cold starts; this deployment is not a guarantee
of zero startup latency or an always-running process.

## Verify the public deployment

```sh
BASE=https://twiggy-genie-pi-navy.vercel.app
curl -fsS "$BASE/health/db"
uv run --locked python -m scripts.smoke_mcp "$BASE"
uv run --locked python -m scripts.run_evals --base-url "$BASE" --limit 40 \
  --output /tmp/twiggy-evals.json
```

Release checks passed for page routes, authenticated MCP discovery, normal
and high-value checkout, SSE completion, saved history, replay rejection,
cancellation and logout. The public evaluation scored 33/40 with zero detected
constraint violations. Test the microphone with a real device over HTTPS
before recording a voice demonstration.

Submission endpoints:

- Web: https://twiggy-genie-pi-navy.vercel.app
- Token: `POST https://twiggy-genie-pi-navy.vercel.app/api/eval/token`
- MCP: https://twiggy-genie-pi-navy.vercel.app/mcp
- OpenAPI docs: https://twiggy-genie-pi-navy.vercel.app/docs
