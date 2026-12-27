# Deployment and submission checks

The Dockerfile builds the Vite client and serves it with FastAPI, including
direct links to `/genie`, `/menu`, `/orders` and `/profile`. The API, assets
and Streamable HTTP `/mcp` endpoint use the same origin. The image runs as
a non-root user and excludes `.env` and local dependency directories.

## Local release rehearsal

Run from the repo root. Copy `.env.example` to `.env` once, add model keys
there, and start the included PostgreSQL service. On Linux, `--network host`
lets the container use the example database URL on `127.0.0.1:5432`.

```sh
docker compose up -d --wait db
docker build -t twiggy-genie:submission .
docker run --rm --network host --env-file .env twiggy-genie:submission alembic upgrade head
docker run --rm --network host --env-file .env twiggy-genie:submission python -m scripts.seed_data
docker run --rm --network host --env-file .env twiggy-genie:submission \
  uvicorn main:app --host 127.0.0.1 --port 8020
```

Open `http://127.0.0.1:8020` and use the checks below in another terminal.
For Docker Desktop or a different network, supply a database URL reachable
from the container and publish `-p 127.0.0.1:8020:8000` instead of host networking.

## Public host

1. Use a container host with HTTPS, streaming responses and persistent
   PostgreSQL. Build the root Dockerfile. The default command listens on
   `0.0.0.0:$PORT` (default `8000`). Use **one replica and one worker** for
   in-process chat sessions. Disable buffering for server-sent events.
2. Configure `DATABASE_URL` with the database provider’s SSL settings and
   `PUBLIC_API_URL` as the exact public HTTPS origin, without a path.
   Set `GEMINI_API_KEY` for language understanding and `GROQ_API_KEY` for
   fallback and voice. Set secrets at runtime, never in the build context.
3. Against that database, run `alembic upgrade head` then
   `python -m scripts.seed_data` as release jobs using the built image.
   Seeding upserts catalogue data and does not clear users or orders.
4. Deploy the web process. Use `/health` for liveness and `/health/db` for a
   database query. Test from outside the host with the public origin.

### Vercel frontend with a container backend

Vercel is suitable for the Vite frontend. Keep FastAPI/MCP on a persistent
container host such as Render with PostgreSQL. The current chat state and
turn lock are process-local; deploying this backend unchanged into
independently scaled functions can lose conversation and approval state.

1. Deploy the backend using the root Dockerfile and the steps above. Record
   its HTTPS origin; verify `/health/db` and the MCP smoke test.
2. Run `vercel login`, then import `s4ndy10/twiggy-genie` in Vercel.
   Set **Root Directory** to `frontend`, framework to **Vite**, install command
   to `npm ci`, build command to `npm run build`, and output directory to `dist`.
3. Before deploying, create `frontend/vercel.json` using this template,
   replacing `BACKEND_HOST` with the actual backend hostname:

   ```json
   {
     "$schema": "https://openapi.vercel.sh/vercel.json",
     "rewrites": [
       {
         "source": "/api/:path*",
         "destination": "https://BACKEND_HOST/api/:path*"
       },
       { "source": "/genie", "destination": "/index.html" },
       { "source": "/menu", "destination": "/index.html" },
       { "source": "/orders", "destination": "/index.html" },
       { "source": "/profile", "destination": "/index.html" }
     ]
   }
   ```

   The proxy preserves the frontend's relative `/api/` URLs. Keep model keys
   and `DATABASE_URL` on the backend; Vite does not need them. External MCP
   clients connect directly to the backend's `/mcp` URL. Set backend
   `PUBLIC_API_URL` to its own origin.
4. Deploy production and verify deep links, guest creation, streamed chat,
   cart editing, separate-turn checkout and voice upload through the proxy.
   Verify the host's current proxy timeout supports complete agent turns.

Deployment was deferred during release preparation: the saved Vercel login
was invalid, and a public backend/database has not been provisioned. The
template is intentionally documentation until a real backend origin exists.

```sh
BASE=http://127.0.0.1:8020  # replace with the HTTPS origin after deployment
curl -fsS "$BASE/health/db"
uv run --locked python -m scripts.smoke_mcp "$BASE"
```

The smoke test verifies anonymous rejection, mints a disposable profile,
discovers eight typed tools, opens R001, checks D0001 and revokes the token.
It does not place an order. In a fresh browser, try the checkout walkthrough
in the [README](../README.md) and verify the microphone over HTTPS.

Submission links: the public repository, the verified HTTPS web origin,
`<origin>/api/eval/token` and `<origin>/mcp`. Do not submit a bearer token;
reviewers can mint their own. The local rehearsal is not a public deployment.
