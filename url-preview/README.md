# URL Preview Microservice

A Django-based microservice that fetches metadata (title, description, favicon) from URLs for the URL Shortener project.

## Project Structure

```
url-preview/
├── short_url_preview/          # Django project config
│   ├── settings/
│   │   ├── base.py            # Base settings
│   │   ├── dev.py             # Development settings
│   │   └── prod.py            # Production settings
│   ├── __init__.py
│   ├── asgi.py                # ASGI config
│   ├── urls.py                # Root URL config
│   └── wsgi.py                # WSGI config
├── preview-app/               # Preview app
│   ├── __init__.py
│   ├── urls.py                # App URLs
│   └── views.py               # Preview endpoint
├── factory/                   # App factory
│   ├── __init__.py
│   └── factory.py             # create_app() function
├── manage.py                  # Django management script
├── requirements.txt           # Python dependencies
├── pyproject.toml             # Project configuration
├── docker-compose.yml         # Docker Compose for dev
├── Dockerfile                 # Docker image
├── .env                       # Environment variables
└── .env.example               # Example environment file
```

## API Endpoint

**Internal only:** the gateway publishes just the docs; other services call the API
inside Docker at `http://preview:8001/api/v1/preview/`.

Swagger: `http://localhost/api/v1/preview/docs/` through the gateway (schema at
`/api/v1/preview/schema/`).

**SSRF guard:** a URL whose host is, or resolves to, a local or private address
(`localhost`, `10.x`, `127.0.0.1.nip.io`, Docker names, `169.254.169.254`) gets `400`.
Redirects are followed one hop at a time, and every hop is checked the same way.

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
