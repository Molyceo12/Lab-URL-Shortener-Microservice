# Two stages: Poetry and its leftovers stay in the builder; the runtime image
# gets only the installed packages and the code.

# Stage 1 (builder): a small Python image that installs the dependencies.
FROM python:3.12-slim AS builder

# pip keeps no download cache and skips its update check: smaller, quieter.
ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Install Poetry and create the venv the app's packages go into.
RUN pip install poetry==2.5.1 && python -m venv /opt/venv

# Poetry installs into the active venv, so activate /opt/venv first.
ENV VIRTUAL_ENV=/opt/venv \
    PATH="/opt/venv/bin:$PATH"

# Work in /build inside the builder.
WORKDIR /build

# Dependency files before the code: the install layer stays cached until they change.
COPY pyproject.toml poetry.lock ./

# --no-root: the code is copied in the runtime stage, not installed as a package.
RUN poetry install --only main --no-root

# Stage 2 (runtime): start clean again, without Poetry.
FROM python:3.12-slim AS runtime

# No .pyc files, logs shown at once, use the venv, prod settings, metrics folder.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    DJANGO_SETTINGS_MODULE=url_shortener.settings.prod \
    PROMETHEUS_MULTIPROC_DIR=/tmp/prometheus

# Don't run as root: a break-in gets a normal user's rights only.
RUN useradd --create-home --uid 1000 app

# Work in /app: the code lives here.
WORKDIR /app

# Take only the installed packages from the builder.
COPY --from=builder /opt/venv /opt/venv

# Copy the code, owned by the app user.
COPY --chown=app:app . .

# The app user writes logs/app.log (app_logs volume) and the metrics files: each
# Gunicorn worker counts alone, and /metrics adds up their files.
RUN mkdir -p /app/logs /tmp/prometheus && chown app:app /app/logs /tmp/prometheus

# Run everything from here as the app user.
USER app

# The app listens on port 8000.
EXPOSE 8000

# The production start; docker-compose overrides it for web-dev and the workers.
CMD ["gunicorn", "url_shortener.factory:create_app()", "--bind", "0.0.0.0:8000", "--workers", "3"]
