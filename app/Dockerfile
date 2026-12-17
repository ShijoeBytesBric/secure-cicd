# Dockerfile for the Python sample service.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Copy application dependencies
COPY app/python/requirements.txt .

# Upgrade setuptools to a version containing patched vendored dependencies.
RUN python -m pip install --no-cache-dir --upgrade \
    "setuptools>=80.10.1" \
    "wheel>=0.46.2"

# Install application dependencies
RUN python -m pip install --no-cache-dir -r requirements.txt \
    && python -m pip check

# Apply OS security updates
RUN apt-get update \
    && apt-get upgrade -y \
    && rm -rf /var/lib/apt/lists/*

# Copy application source
COPY app/python/ ./app/python/

# Run with an unprivileged system account without an interactive shell.
RUN groupadd --system appuser \
    && useradd --system --gid appuser --no-create-home --shell /usr/sbin/nologin appuser

USER appuser

EXPOSE 5000

CMD ["python", "app/python/src/app.py"]
