FROM node:22-bookworm-slim AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir uv
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
ENV PATH="/app/.venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PORT=8000
COPY alembic.ini main.py ./
COPY migrations/ migrations/
COPY scripts/ scripts/
COPY twiggy/ twiggy/
COPY twiggy_mcp/ twiggy_mcp/
COPY --chown=10001:10001 1797832421911-twiggy_genie_v1/ 1797832421911-twiggy_genie_v1/
COPY --from=web /web/dist frontend/dist
USER 10001
CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port \"$PORT\""]
