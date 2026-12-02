# URL Preview Microservice

A Django-based microservice that fetches metadata (title, description, favicon) from URLs for the URL Shortener project.

## Project Structure

```
url-preview/
├── short_url_preview/          # Django project config
│   ├── settings/              # base, dev, prod (timeouts, retries, breaker)
│   ├── network/
│   │   └── circuit_breaker.py # Per-domain breaker, state in Redis
│   ├── factory.py             # create_app(env)
│   ├── urls.py                # Root URL config
│   ├── asgi.py
│   └── wsgi.py
├── preview_app/               # Preview app
│   ├── exceptions/            # errors.py (API errors), transient.py
│   ├── serializers/           # request.py, response.py, error.py
│   ├── services/              # fetch.py, fetch_html.py (download + retries), parser.py
│   ├── utils/constants.py     # Headers, limits, schemes
│   ├── validations/url.py     # SSRF guard: public hosts only
│   ├── views/preview.py       # POST /api/v1/preview/
│   └── urls.py
├── tests/
│   ├── unit/                  # services, parsing, resilience
│   └── integration/           # endpoint and docs
├── manage.py                  # Django management script
├── requirements.txt           # Python dependencies
├── pyproject.toml             # Project configuration
├── docker-compose.yml         # Docker Compose for dev
├── Dockerfile                 # Docker image
├── .env                       # Environment variables
└── .env.example               # Example environment file
```

## API Endpoint

**Internal only, service token required:** the gateway publishes just the docs; other services call the API
inside Docker at `http://preview:8001/api/v1/preview/`.

Swagger: `http://localhost/api/v1/preview/docs/` through the gateway (schema at
`/api/v1/preview/schema/`).

**SSRF guard:** a URL whose host is, or resolves to, a local or private address
(`localhost`, `10.x`, `127.0.0.1.nip.io`, Docker names, `169.254.169.254`) gets `400`.
Redirects are followed one hop at a time, and every hop is checked the same way.

**Resilience:** a fetch that fails with a connection error, timeout or 5xx is tried
3 times in all, waiting 0.5 s then 1 s. Each target domain has its own circuit breaker,
its count kept in the service's own Redis (`preview-redis`) so every worker shares it:
after 3 failed fetches the domain gets `503` for 60 s without being requested.
400, 415 and 4xx don't count. If Redis is down, pages are fetched without the breaker.

**POST** `/api/v1/preview/`

Request:
```json
{
  "url": "https://example.com"
}
```

Response:
```json
{
  "title": "Example Domain",
  "description": "This domain is for use in illustrative examples...",
  "favicon": "https://example.com/favicon.ico"
}
```

## Quick Start

### Local Development

```bash
# Install dependencies
pip install -r requirements.txt

# Run development server
python manage.py runserver 8001
```

### Docker

```bash
# Build and run
docker compose up --build

# Or detached
docker compose up -d --build
```

Service runs at `http://localhost:8001/api/v1/preview/`

## Configuration

Copy `.env.example` to `.env` and adjust:

```bash
cp .env.example .env
```

Key settings:
- `SECRET_KEY` - Django secret key (generate for production)
- `DEBUG` - Debug mode (True/False)
- `ALLOWED_HOSTS` - Comma-separated hostnames
- `DATABASE_URL` - Database URL (defaults to SQLite)
- `REDIS_URL` - Redis for the per-domain circuit breaker (Docker sets `redis://preview-redis:6379/0`)
- `SERVICE_JWT_PUBLIC_KEY` - Checks the main app's service JWT (see root README "Service-to-service auth")
- `DJANGO_ENV` - Environment (dev/prod)
- `DJANGO_SETTINGS_MODULE` - Settings module to use

## Tech Stack

- **Framework**: Django 5.2+
- **API**: Django REST Framework
- **HTTP Client**: requests
- **HTML Parsing**: BeautifulSoup4
- **WSGI Server**: gunicorn
- **Database**: SQLite (dev) / PostgreSQL (prod via DATABASE_URL)
- **Logging**: python-json-logger

## Deployment

For production, set `DJANGO_ENV=prod` and configure:
- `SECRET_KEY` - Strong random key
- `DEBUG=False`
- `ALLOWED_HOSTS` - Your domain(s)
- `DATABASE_URL` - PostgreSQL connection string
- `SECURE_SSL_REDIRECT=True` (if behind HTTPS proxy)
