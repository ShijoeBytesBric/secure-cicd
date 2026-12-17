# syntax=docker/dockerfile:1
# Dockerfile for the Python sample service.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# Bootstrap a pinned uv release, install only locked runtime dependencies,
# then remove uv itself from the final image.
COPY app/python/pyproject.toml app/python/uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    python -m pip install --no-cache-dir --upgrade "setuptools>=80.10.1" "wheel>=0.46.2" "uv==0.10.0" \
    && uv sync --locked --no-dev --no-install-project \
    && uv pip check \
    && /usr/local/bin/python -m pip uninstall -y uv

# Apply OS security updates.
RUN apt-get update \
    && apt-get upgrade -y \
    && rm -rf /var/lib/apt/lists/*

# Copy application source after dependencies to preserve the dependency layer.
COPY app/python/ ./app/python/

# Run with an unprivileged system account without an interactive shell.
RUN groupadd --system appuser \
    && useradd --system --gid appuser --no-create-home --shell /usr/sbin/nologin appuser

USER appuser

EXPOSE 5000

CMD ["python", "app/python/src/app.py"]
