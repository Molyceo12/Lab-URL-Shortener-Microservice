# URL Shortener Microservice

A URL shortener (like Bitly) built with Django and Django REST Framework. It
turns a long URL into a short code and redirects the short code back to the
original URL.

![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![Django](https://img.shields.io/badge/Django-5.2%20LTS-0C4B33)
![Coverage](https://img.shields.io/badge/coverage-100%25-brightgreen)

## Architecture

```mermaid
graph LR
    Client((Client)) -->|request| Gunicorn(Gunicorn<br/>8000)
    Gunicorn --> Views(Django views)

    Views --> A(List + create<br/>/api/v1/urls/)
    Views --> B(Detail, update, delete<br/>/api/v1/urls/code/)
    Views --> C(Redirect<br/>/code/)

    A --> DB[(PostgreSQL<br/>5432)]
    B --> DB
    C -->|1. cache first| Redis[(Redis<br/>6379)]
    C -->|2. on a miss| DB
    C -->|3. queue the click| Redis

    Redis -->|tasks| Worker(Celery worker)
    Beat(Celery beat<br/>00:00 UTC) -->|archive task| Redis
    Worker -->|save click / archive| DB

    DB -->|JSON / 302| Client

    Gunicorn -.->|JSON logs| Log[/logs/app.log/]
    Worker -.-> Log
    Log -.->|tail| Alloy(Alloy) -.-> Loki[(Loki<br/>7 days)] -.-> Grafana(Grafana<br/>3000)
```

### Services overview

- **Web (`web`)**: Gunicorn runs Django on port `8000`.
  - **URL API** (`/api/v1/urls/`): create, list (filters, 20 per page), detail with
    click stats, update and delete short URLs.
  - **Redirect** (`/<code or alias>/`): sends the visitor on (`302`) and queues the click.
  - **Swagger** (`/api/docs/`) and **Django admin** (`/admin/`).
  - **Messages**: every success body has a `message` field first (a serializer field; lists put it on the page); errors keep DRF's shape (`{"detail": ...}` or field errors).
  - **Health** (`/health/`): `{"database": "ok", "redis": "ok"}` (200), or `503`
    with the failed one as `"down"`. Public; Docker polls it to mark `web` healthy.
  - **Logs**: one JSON object per line, to the console and `logs/app.log` (in the
    `app_logs` volume). Web, worker and beat share the file safely
    (`ConcurrentRotatingFileHandler`).
  - **Security warnings**: every 401 (failed login, bad token), 403 and 429 logs a
    WARNING with `status`, `method`, `path`, `ip`, `user`, `detail`; never the body.
    Unhandled errors log an ERROR with the stack trace.
- **PostgreSQL (`db`)**: stores users, short URLs, tags and clicks in the
  `postgres_data` volume; open it from your PC on port `5433` (e.g. pgAdmin).
- **Redis (`redis`)**: the Django cache, on port `6380` from your PC.
  - **Redirect cache**: key `url:<code or alias>` → `{id, original_url}`. A miss
    reads PostgreSQL and fills the key.
  - **TTL**: 1 day, or less so the key dies when the URL expires.
  - **Invalidation**: saving or deleting a URL (API, admin, cascade, shell) deletes its
    keys, old alias too, after the commit (`shortener/signals.py`). Bulk
    `.update()` / `.delete()` must call `forget_urls()` (`shortener/services/cache.py`).
  - **Rate limits**: counts are shared by all Gunicorn workers.
  - If Redis is down, cache calls fail quietly: redirects use PostgreSQL.
  - **Celery queue**: Redis DB `1`, apart from the cache in DB `0`.
- **Celery worker (`worker`)**: runs tasks from the queue (`shortener/tasks.py`).
  - `track_click_task`: saves the click (country, city) and adds 1 to
    `click_count`, so the redirect doesn't wait (write-behind). DB down → retried
    after 1s, 2s, 4s. URL deleted meanwhile → click dropped with a warning.
  - A task leaves the queue only when it finishes: a crashed worker's task runs again.
- **Celery beat (`beat`)**: every night at 00:00 UTC queues `archive_expired_urls`,
  which switches off (`is_active=False`) expired URLs and clears their cache. Rows
  and clicks stay. Run only one beat, or tasks are queued twice.
- **Logs (`alloy`, `loki`, `grafana`)**: Alloy tails `logs/app.log` and sends it to
  Loki (kept 7 days), labelled by `level` and `logger`. Grafana on port `3000`
  (user `admin`, password `GRAFANA_ADMIN_PASSWORD` from `.env`) has Loki ready:
  Explore → `{level="WARNING"}` shows the security warnings.

## Setup

```bash
git clone https://github.com/Molyceo12/AmaliTech_Python_Backend_Labs.git
cd AmaliTech_Python_Backend_Labs/DJANGO/url-shortener-microservice
cp .env.example .env              # SECRET_KEY, ALLOWED_HOSTS, POSTGRES_*, GRAFANA_ADMIN_PASSWORD
```

With Docker (Gunicorn + PostgreSQL 16 + Redis 7 + Celery worker and beat + Loki/Grafana):

```bash
docker compose up --build -d       # start everything
curl http://localhost:8000/health/ # {"database": "ok", "redis": "ok"}
docker compose ps                  # web shows (healthy)
docker compose exec redis redis-cli keys "*url:*"   # cached short URLs
docker compose logs -f worker      # clicks being saved
docker compose exec worker celery -A url_shortener call shortener.tasks.archive_expired_urls   # archive now
docker compose run --rm seed       # add the sample data (seeders)
docker compose down -v             # stop and delete the database (fresh start)
```

Without Docker (SQLite):

```bash
python -m pip install poetry
python -m poetry install
python -m poetry run python manage.py migrate
python -m poetry run python manage.py runserver
```

The cache uses Redis at `REDIS_URL` (default `redis://localhost:6380/0`) and Celery
at `CELERY_BROKER_URL` (default `redis://localhost:6380/1`); start Redis with
`docker compose up -d redis`, then the worker and beat (`--pool=solo`: Celery's
default pool doesn't run on Windows):

```bash
python -m poetry run celery -A url_shortener worker -l info --pool=solo
python -m poetry run celery -A url_shortener beat -l info
```

Tests use an in-memory cache and run tasks at once (no Redis, no worker).

Tests and code checks:

```bash
python -m poetry run python -m pytest --cov                 # run the tests with coverage
python -m poetry run python -m pytest tests/unit          # unit tests only
python -m poetry run python -m pytest tests/integration   # API + redirect tests only
python -m poetry run python -m pre_commit run --all-files   # pre-commit hooks: ruff, Black, pylint, mypy
```

Admin user and sample data (seeders, dev only):

```bash
python -m poetry run python manage.py createsuperuser   # email, username, password
python -m poetry run python manage.py seed_dev          # 1 user, tags, 5 URLs, clicks
```

Swagger UI: http://localhost:8000/api/docs/

Logs are JSON lines on the console and in `logs/app.log` (5 MB per file, last 3
kept; gitignored). In Docker the file lives in the `app_logs` volume:

```bash
docker compose logs -f web                          # console logs
docker compose exec web tail -f logs/app.log        # the log file
```

Grafana: http://localhost:3000 → Explore → Loki → `{level="WARNING"}` or
`{logger="shortener.tasks"}`.

## API endpoints

| Method | Route | What it does |
|---|---|---|
| `POST` | `/api/v1/urls/` | creates a short URL (optional alias, expiry, title, description, tags) |
| `GET` | `/api/v1/urls/` | lists short URLs, 20 per page |
| `GET` | `/api/v1/urls/<short_code>/` | shows one URL with `total_clicks` and `clicks_by_country` |
| `PUT` / `PATCH` | `/api/v1/urls/<short_code>/` | changes a URL |
| `DELETE` | `/api/v1/urls/<short_code>/` | deletes a URL (204, no body) |
| `GET` | `/<short_code or alias>/` | redirects to the original URL and records a click |
| `GET` | `/health/` | database and Redis status (200 or 503) |
| `GET` | `/api/docs/` | Swagger UI |
| `GET` | `/api/schema/` | OpenAPI schema |

List filters: `?status=active`, `?status=expired`, `?ordering=popular` (can be combined).
