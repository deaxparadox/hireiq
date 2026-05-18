# backend/Dockerfile
# Multi-stage build. Builder compiles Python wheels into an isolated /install
# prefix; runtime copies that prefix in, downloads the spaCy NER model,
# adds the app source, and drops privileges. Built from the backend/ dir
# (build context = backend/). docker-compose wires this via
# `build.context: ./backend` so the same Dockerfile works locally and in CI.

# ── Stage 1: builder ───────────────────────────────────────────────────────────
FROM python:3.12-slim AS builder

WORKDIR /app

# System deps needed to compile some Python packages (cryptography, Pillow,
# orjson, etc.). Removed from runtime image — kept only here.
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        libffi-dev \
        libssl-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

# Install Python deps into an isolated prefix so we can copy them clean.
RUN pip install --upgrade pip \
    && pip install --prefix=/install --no-cache-dir -r requirements.txt

# ── Stage 2: runtime ───────────────────────────────────────────────────────────
FROM python:3.12-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8000

WORKDIR /app

# Runtime needs curl for the HEALTHCHECK; everything else came from the
# builder. Keep this list as small as possible.
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

# Copy installed Python packages and console scripts from the builder stage.
COPY --from=builder /install /usr/local

# Download the spaCy NER model now that spaCy is in /usr/local. cv_pii.py
# falls back to regex-only PII detection if the model is missing, so this
# step lifts that quality for production. Done in the runtime stage because
# `python -m spacy download` doesn't support --target/--prefix and writes
# directly to the active site-packages.
RUN python -m spacy download en_core_web_sm

# Copy application source.
COPY . .

# Drop privileges. Owns /app so any runtime-created files (logs, sqlite
# checkpoints) don't fail with PermissionError. UID 1001 is regular
# (not system) — `-r` would warn since it expects UID < SYS_UID_MAX.
RUN useradd --uid 1001 --user-group --create-home --shell /bin/bash appuser \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# Hit the public health endpoint registered in main.py. --fail returns
# nonzero on 4xx/5xx so the container is marked unhealthy.
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD curl --fail --silent --show-error "http://127.0.0.1:${PORT}/health" || exit 1

# sh -c so $PORT expands at runtime; `exec` replaces the shell with
# uvicorn so it inherits PID 1 and SIGTERM reaches the FastAPI shutdown
# event handler. Without `exec`, the shell stays PID 1 and swallows the
# signal — graceful shutdown never fires.
CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port ${PORT} --workers ${UVICORN_WORKERS:-4}"]
