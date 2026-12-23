# twiggy-genie
AI-powered food ordering platform using MCP, LLM agents, and a secure commerce backend. Built for the India AI Open Round 2.

## Run locally

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run:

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

Run `uv run python -m pytest` to check the dataset.

Run `uv run alembic upgrade head` again after pulling new migrations. It applies pending schema changes to the database selected by `DATABASE_URL`.

If the API is already running, restart it to load `.env`. Run `curl http://127.0.0.1:8000/health/db` to check that the API can execute a query. It returns HTTP 200 on success or 503 when PostgreSQL is unavailable.

PostgreSQL 17 listens only on `127.0.0.1:5432`. The example credentials are for local development only. `docker compose down` stops the database and keeps its data in a named volume.

For production, set `DATABASE_URL` to the PostgreSQL connection string from Neon, including its SSL settings.
