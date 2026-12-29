FROM python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
      ca-certificates curl docker.io git \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir uv

COPY pyproject.toml uv.lock alembic.ini scanners.lock README.md ./
COPY src ./src
COPY alembic ./alembic
COPY scripts ./scripts
COPY truth ./truth

RUN uv sync --frozen --no-dev \
    && groupadd --gid 10001 gamut \
    && useradd --uid 10001 --gid gamut --create-home gamut \
    && mkdir -p /app/data/runs /app/data/uploads \
    && chown -R gamut:gamut /app

ENV PATH="/app/.venv/bin:$PATH"

USER gamut
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn gamut.api.app:app --host 0.0.0.0 --port 8000 --workers ${GAMUT_API_WORKERS:-2} --proxy-headers --forwarded-allow-ips='*'"]
