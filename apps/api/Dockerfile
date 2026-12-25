FROM ghcr.io/astral-sh/uv:0.9-python3.13-trixie-slim

WORKDIR /srv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-cache
COPY app ./app
COPY migrations ./migrations

RUN useradd --system api
USER api
ENV PATH=/srv/.venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
# One process: it holds the running queries. It brings the database up to date when it starts.
CMD ["uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"]
