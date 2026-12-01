# syntax=docker/dockerfile:1
# Backend API image: CPU-only and torch-free. Queries are embedded with ONNX
# Runtime (backend/core/embedder.py); the corpus was embedded offline with torch.
# Context = repo root (needs pyproject.toml + uv.lock, which live here).
FROM python:3.12-slim

# uv, same version as CI (static binaries from the official image).
COPY --from=ghcr.io/astral-sh/uv:0.12.19 /uv /uvx /bin/

ENV UV_PROJECT_ENVIRONMENT=/app/.venv \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    HF_HOME=/app/.cache/huggingface \
    ENVIRONMENT=prod \
    PORT=8080

WORKDIR /app

# 1) Server dependencies only. `--no-default-groups` leaves out `dev` and
#    `pipeline` (torch, sentence-transformers, spaCy…): the same set CI's
#    `serving` job tests.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-default-groups

# 2) App code: backend/ only (api/, core/ incl. core/data/gazetteer.json, and
#    alembic/ so the image can run its own migrations). The serving path never
#    imports data_pipeline/.
COPY backend/ ./backend/

# 3) Pre-bake the pinned ONNX model + tokenizer (~436 MB) so startup never
#    downloads; then forbid hub access at runtime. Call the venv python directly,
#    not `uv run` (which would re-sync the default groups).
WORKDIR /app/backend
RUN /app/.venv/bin/python -c "from core.embedder import ensure_model_files; ensure_model_files()"
ENV HF_HUB_OFFLINE=1

# uvicorn trusts X-Forwarded-For only from FORWARDED_ALLOW_IPS (default
# 127.0.0.1); behind a reverse proxy, set it to the proxy's address so rate
# limits see the visitor's IP.
CMD ["sh", "-c", "/app/.venv/bin/uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
