FROM ghcr.io/astral-sh/uv:0.8.3 AS uv
FROM public.ecr.aws/docker/library/python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/app/.venv

COPY --from=uv /uv /uvx /bin/
WORKDIR /app

COPY backend/pyproject.toml backend/uv.lock* ./backend/
RUN uv sync --project backend --no-dev

COPY backend ./backend
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONPATH="/app/backend"

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "8000"]
