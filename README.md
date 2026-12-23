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
