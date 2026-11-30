# syntax=docker/dockerfile:1
# Imagem do pipeline de dados (ingestão + transformação).
# O dashboard é construído separadamente via Node no workflow de deploy.

FROM python:3.12-slim AS runtime

COPY --from=ghcr.io/astral-sh/uv:0.5 /uv /uvx /bin/

ENV UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml uv.lock README.md ./
COPY src ./src
RUN uv sync --frozen --no-dev --no-editable

COPY dbt ./dbt

ENV PATH="/app/.venv/bin:$PATH"

ENTRYPOINT ["radar"]
CMD ["--help"]
