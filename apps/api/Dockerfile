FROM ghcr.io/astral-sh/uv:0.11.25 AS uv
FROM python:3.12-slim

RUN --mount=type=bind,from=uv,source=/uv,target=/usr/local/bin/uv \
    --mount=type=bind,source=apps/api,target=/source \
    mkdir -p /srv/api \
    && cd /srv/api \
    && cp /source/pyproject.toml /source/uv.lock . \
    && uv sync --locked --no-dev --no-cache \
    && cp -R /source/app /source/alembic.ini /source/migrations . \
    && chmod -R a+rX app alembic.ini migrations \
    && useradd --system --no-create-home leadradar

WORKDIR /srv/api
USER leadradar
EXPOSE 8000
CMD ["sh", "-c", ".venv/bin/alembic upgrade head && exec .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000"]
