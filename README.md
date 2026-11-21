# URL Shortener Microservice

A URL shortener (like Bitly) built with Django and Django REST Framework.

![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![Django](https://img.shields.io/badge/Django-5.2%20LTS-0C4B33)

## Architecture

```mermaid
graph LR
    Client((Client)) --> Web(Gunicorn + Django<br/>8000)
    Web --> Redis[(Redis)]
    Web --> DB[(PostgreSQL)]
    Redis --> Worker(Celery worker)
    Beat(Celery beat) --> Redis
    Worker --> DB
    Web -.-> Log[/logs/app.log/]
    Worker -.-> Log
    Log -.-> Alloy(Alloy) -.-> Loki[(Loki)] -.-> Grafana(Grafana<br/>3000)
```

## Setup

```bash
git clone https://github.com/Molyceo12/Lab-URL-Shortener-Microservice.git
cd Lab-URL-Shortener-Microservice
cp .env.example .env               # fill in the values
```

Docker:

```bash
docker compose up --build -d                          # start
docker compose exec web python manage.py seed_dev     # seeders
docker compose exec web python manage.py createsuperuser
docker compose down -v                                # stop and delete data
```

Without Docker:

```bash
python -m pip install poetry
python -m poetry install
python -m poetry run python manage.py migrate
python -m poetry run python manage.py runserver
```

Tests:

```bash
python -m poetry run python -m pytest --cov
python -m poetry run python -m pre_commit run --all-files
```

## Links

| What | URL |
|---|---|
| Swagger | http://localhost:8000/api/docs/ |
| Admin | http://localhost:8000/admin/ |
| Health | http://localhost:8000/health/ |
| Grafana | http://localhost:3000 |

## API endpoints

| Method | Route | What it does |
|---|---|---|
| `POST` | `/api/v1/auth/register/` | create an account |
| `POST` | `/api/v1/auth/login/` | get access and refresh tokens |
| `POST` | `/api/v1/auth/refresh/` | get a new access token |
| `POST` | `/api/v1/account/upgrade/` | switch between Free and Premium |
| `POST` | `/api/v1/urls/` | create a short URL |
| `GET` | `/api/v1/urls/` | list your URLs (`?status=`, `?ordering=popular`, `?tag=`) |
| `GET` | `/api/v1/urls/<short_code>/` | one URL with `clicks_by_country` |
| `PUT` / `PATCH` | `/api/v1/urls/<short_code>/` | update a URL |
| `DELETE` | `/api/v1/urls/<short_code>/` | delete a URL |
| `GET` | `/api/v1/analytics/<short_code>/` | analytics (Premium) |
| `GET` | `/<short_code or alias>/` | redirect |
| `GET` | `/health/` | database and Redis status |
