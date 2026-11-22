# URL Shortener Microservice

A URL shortener (like Bitly) built with Django and Django REST Framework.

![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![Django](https://img.shields.io/badge/Django-5.2%20LTS-0C4B33)

## Architecture

```mermaid
graph LR
    Client((Client)) --> Web(Gunicorn<br/>8000)

    subgraph Django
        Auth(Auth + upgrade<br/>/api/v1/auth/)
        URLs(URL API<br/>/api/v1/urls/)
        Analytics(Analytics<br/>/api/v1/analytics/)
        Redirect(Redirect<br/>/code/)
        Health(Health<br/>/health/)
    end

    Web --> Auth & URLs & Analytics & Redirect & Health

    Auth --> DB[(PostgreSQL)]
    URLs --> DB
    Analytics --> DB
    Redirect -->|cache| Redis[(Redis)]
    Redirect -->|miss| DB
    Redirect -->|click task| Redis
    Health --> DB & Redis

    Redis --> Worker(Celery worker)
    Beat(Celery beat) -->|nightly archive| Redis
    Worker --> DB

    Web -.-> Log[/logs/app.log/]
    Worker -.-> Log

    Prometheus(Prometheus<br/>9090) -.->|/metrics| Web
    Prometheus -.-> RE(Redis exporter) -.-> Redis
    Prometheus -.-> PE(Postgres exporter) -.-> DB
    Grafana(Grafana<br/>3000) -.-> Prometheus
```

## Setup

```bash
git clone https://github.com/Molyceo12/Lab-URL-Shortener-Microservice.git
cd Lab-URL-Shortener-Microservice
cp .env.example .env               # fill in the values
python -c "import secrets; print(secrets.token_urlsafe(50))"   # SECRET_KEY (32+ chars), METRICS_TOKEN
```

Docker, prod (Gunicorn, 3 workers):

```bash
docker compose --profile prod up --build -d
docker compose exec web python manage.py createsuperuser
docker compose logs -f web
```

Docker, dev (auto-reload, seeders):

```bash
docker compose --profile dev up --build -d
docker compose exec web-dev python manage.py seed_dev
docker compose exec web-dev python manage.py createsuperuser
docker compose logs -f web-dev
```

Docker, other:

```bash
docker compose ps                     # status (web shows healthy)
docker compose logs -f worker         # Celery worker
docker compose down                   # stop
docker compose down -v                # stop and delete data
```

Without Docker:

```bash
python -m pip install poetry
python -m poetry install
docker compose up -d redis
python -m poetry run python manage.py migrate
python -m poetry run python manage.py seed_dev
python -m poetry run python manage.py runserver
python -m poetry run celery -A url_shortener worker -l info --pool=solo
python -m poetry run celery -A url_shortener beat -l info
```

Pre-commit hooks (ruff, Black, pylint, mypy):

```bash
python -m poetry run pre-commit install           # run on every commit
python -m poetry run pre-commit run --all-files   # run now
```

Tests:

```bash
python -m poetry run python -m pytest --cov
python -m poetry run python -m pytest tests/unit
python -m poetry run python -m pytest tests/integration
```

## Links

| What | URL |
|---|---|
| Swagger | http://localhost:8000/api/docs/ |
| Admin | http://localhost:8000/admin/ |
| Health | http://localhost:8000/health/ |
| Grafana (dashboard "URL Shortener") | http://localhost:3000 |
| Prometheus targets | http://localhost:9090/targets |

## API endpoints

| Method | Route | What it does |
|---|---|---|
| `POST` | `/api/v1/auth/register/` | create an account |
| `POST` | `/api/v1/auth/login/` | access token in JSON, refresh token in an HttpOnly cookie |
| `POST` | `/api/v1/auth/refresh/` | new access token; new refresh cookie (old one stops working) |
| `POST` | `/api/v1/auth/logout/` | log out: both tokens stop working, cookie deleted |
| `POST` | `/api/v1/account/upgrade/` | switch between Free and Premium |
| `POST` | `/api/v1/urls/` | create a short URL |
| `GET` | `/api/v1/urls/` | list your URLs (`?status=`, `?ordering=popular`, `?tag=`) |
| `GET` | `/api/v1/urls/<short_code>/` | one URL with `clicks_by_country` |
| `PUT` / `PATCH` | `/api/v1/urls/<short_code>/` | update a URL |
| `DELETE` | `/api/v1/urls/<short_code>/` | delete a URL |
| `GET` | `/api/v1/analytics/<short_code>/` | analytics (Premium) |
| `GET` | `/<short_code or alias>/` | redirect |
| `GET` | `/health/` | database and Redis status |
