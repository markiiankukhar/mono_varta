# ─────────────────────────────────────────────────────────────────────────────
# Dockerfile for Mono Varta
# ─────────────────────────────────────────────────────────────────────────────
#
# What is a Dockerfile?
#   A recipe that tells Docker how to build an "image" — a snapshot of your app
#   with all its dependencies, ready to run anywhere (your laptop, a server, the cloud).
#
# This single Dockerfile is used for ALL services:
#   - Flask web server
#   - Celery worker (background tasks)
#   - Celery beat (task scheduler)
#
# The difference is the COMMAND each service runs (defined in docker-compose.yml).
# ─────────────────────────────────────────────────────────────────────────────

# Start from the official Python 3.13 image (slim = smaller, no extra packages)
FROM python:3.13-slim

# Set working directory inside the container.
# All subsequent commands run from /app.
WORKDIR /app

# Install system dependencies needed for:
# - psycopg2 (PostgreSQL driver): libpq-dev, gcc
# - WeasyPrint (PDF rendering): libpango, libcairo, libgdk-pixbuf, libffi
# After installing, clean up apt cache to keep the image small.
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        gcc \
        libpq-dev \
        libpango-1.0-0 \
        libpangocairo-1.0-0 \
        libgdk-pixbuf-2.0-0 \
        libcairo2 \
        libffi-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first (before source code).
# Why? Docker caches layers. If requirements.txt didn't change,
# Docker skips reinstalling dependencies — much faster rebuilds!
COPY requirements.txt ./

# Install Python dependencies with pip.
# --no-cache-dir: don't store pip's cache (saves ~50MB in the image)
# No need for a virtual environment inside Docker — the container IS the isolation.
RUN pip install --no-cache-dir -r requirements.txt

# Now copy the rest of the source code.
# This layer changes every time you edit code, but the dependencies layer above is cached.
COPY . .

# Tell Python not to buffer stdout/stderr.
# Without this, print() output might not appear in `docker logs` in real-time.
ENV PYTHONUNBUFFERED=1

# Expose port 5000 (Flask's default port).
# This is documentation — it tells other developers which port the app uses.
EXPOSE 5000

# Default command: run the Flask dev server.
# In docker-compose.yml, we override this for Celery worker and beat.
CMD ["flask", "--app", "src:create_app", "run", "--host", "0.0.0.0"]
