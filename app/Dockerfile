# Multi-stage Dockerfile for the secure-cicd reference project.
FROM python:3.11-slim AS base

WORKDIR /app

# Copy application dependencies
COPY app/python/requirements.txt .

# Upgrade setuptools to a version containing patched vendored dependencies.
RUN python -m pip install --no-cache-dir --upgrade \
    "setuptools>=80.10.1" \
    "wheel>=0.46.2"

# Install application dependencies
RUN python -m pip install --no-cache-dir -r requirements.txt

# Verify dependency consistency
RUN python -m pip check

# Apply OS security updates
RUN apt-get update \
    && apt-get upgrade -y \
    && rm -rf /var/lib/apt/lists/*

# Copy application source
COPY app/python/ ./app/python/

# Create non-root user
RUN useradd -m -s /bin/bash appuser

USER appuser

EXPOSE 5000

CMD ["python", "app/python/src/app.py"]
