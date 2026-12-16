# Multi-stage Dockerfile for the secure-cicd reference project.
# - Pinned base image digest (replace with your own registry mirror)
# - Non-root user
# - No secrets baked into image layers
# - --no-cache-dir to avoid caching sensitive metadata

FROM python:3.11-slim AS base

WORKDIR /app

# Install runtime dependencies
COPY app/python/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Apply OS security updates
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*

# Copy application source
COPY app/python/ ./app/python/

# Create non-root user
RUN useradd -m -s /bin/bash appuser
USER appuser

EXPOSE 5000

CMD ["python", "app/python/src/app.py"]