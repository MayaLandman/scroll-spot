# syntax=docker/dockerfile:1.7
# One image runs both the API (default command) and the workers (`scrollspot worker`).

# ---- 1. Build the web app -------------------------------------------------------------
FROM node:25-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---- 2. Python service ----------------------------------------------------------------
FROM python:3.12-slim AS app
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /usr/local/bin/uv

RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg tzdata \
 && rm -rf /var/lib/apt/lists/*

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH=/opt/venv/bin:$PATH

WORKDIR /app
# Dependencies first, so code changes don't reinstall them.
COPY backend/pyproject.toml backend/uv.lock backend/README.md ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --all-extras --no-install-project
COPY backend/src ./src
COPY backend/alembic.ini ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --all-extras

# Download the Whisper model at build time, readable by the app user, so the first
# request is not slow.
ENV HF_HOME=/opt/hf
RUN python -c "from faster_whisper import WhisperModel; WhisperModel('small', compute_type='int8')" \
 && chmod -R a+rX /opt/hf

COPY --from=web /web/dist /app/web

RUN useradd --create-home app && mkdir /data && chown app /data
USER app
ENV SCROLLSPOT_DATA_DIR=/data \
    SCROLLSPOT_WEB_DIST=/app/web \
    SCROLLSPOT_LOG_FORMAT=json
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health')"
CMD ["uvicorn", "scrollspot.api.app:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
