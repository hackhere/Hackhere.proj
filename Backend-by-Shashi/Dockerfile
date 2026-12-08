FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN pip install --no-cache-dir uv && uv sync --frozen --no-dev
COPY app ./app

# Run as an ordinary user, not root.
RUN useradd --create-home --uid 10001 api && chown -R api /app
USER api

# Cloud Run sets PORT; 8080 elsewhere. One worker per container: the in-process
# limits and background jobs assume it (scale with more containers instead).
EXPOSE 8080
CMD ["sh", "-c", "exec /app/.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080} --no-server-header"]
