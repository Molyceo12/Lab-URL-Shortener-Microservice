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
    URLs -->|title, description, favicon<br/>3 tries, breaker in Redis| Preview(Preview service<br/>preview:8001)
    Analytics --> DB
    Redirect -->|cache| Redis[(Redis)]
    Redirect -->|miss| DB
    Redirect -->|click into the clicks queue| MQ[(RabbitMQ)]
    Health --> DB & Redis

    MQ --> Worker(Celery worker)
    Beat(Celery Beat) -->|flush clicks every 5 s, nightly archive| MQ
    Worker --> DB

    Web -.-> Log[/logs/app.log/]
    Worker -.-> Log

    Prometheus(Prometheus) -.->|/metrics| Web
    Prometheus -.-> RE(Redis exporter) -.-> Redis
    Prometheus -.-> PE(Postgres exporter) -.-> DB
    Prometheus -.->|:15692| MQ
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
docker compose logs -f beat           # Celery Beat: one scheduler, runs the nightly archive
docker compose up -d --scale worker=3 # more workers; the schedule still runs once
docker compose down                   # stop
docker compose down -v                # stop and delete data
```

Pre-commit hooks (ruff, Black, pylint, mypy):

```bash
python -m pip install poetry && python -m poetry install   # tools for hooks and tests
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
| Swagger | http://localhost/api/docs/ |
| Admin | http://localhost/admin/ |
| Health | http://localhost/health/ |
| Grafana (dashboard "URL Shortener") | http://localhost/grafana/ |

These go through the root API gateway (see the [root README](../README.md)); the
app's own port 8000 isn't published.

## API endpoints

| Method | Route | What it does |
|---|---|---|
| `POST` | `/api/v1/auth/register/` | create an account |
| `POST` | `/api/v1/auth/login/` | access and refresh tokens in HttpOnly cookies (not in the JSON) |
| `POST` | `/api/v1/auth/refresh/` | new access cookie replaces the expired one; new refresh cookie (old one stops working) |
| `POST` | `/api/v1/auth/logout/` | log out: both tokens stop working, both cookies deleted |
| `POST` | `/api/v1/account/upgrade/` | switch between Free and Premium |
| `POST` | `/api/v1/urls/` | create a short URL |
| `GET` | `/api/v1/urls/` | list your URLs (`?status=`, `?ordering=popular`, `?tag=`) |
| `GET` | `/api/v1/urls/<short_code>/` | one URL with `clicks_by_country` |
| `PUT` / `PATCH` | `/api/v1/urls/<short_code>/` | update a URL |
| `DELETE` | `/api/v1/urls/<short_code>/` | delete a URL |
| `GET` | `/api/v1/analytics/<short_code>/` | analytics (Premium) |
| `GET` | `/<short_code or alias>/` | redirect |
| `GET` | `/health/` | database and Redis status |

After login the browser sends the `access` cookie with every request, Swagger
included, so no **Authorize** step is needed. A `Bearer` header still works and
wins over the cookie. When the access token expires (401), call
`/api/v1/auth/refresh/`.

**Why tokens are in cookies, not the JSON** (the brief says login returns them):
login does return both tokens, as `HttpOnly` cookies. JavaScript can't read
those, so an XSS bug can't steal a token; a token in the JSON would end up in
`localStorage`, where any script can read it. `SameSite=Strict` keeps other sites
from sending the cookies. Postman and Swagger keep cookies too, so nothing extra
is needed to test.

**Why `IsOwner`, not `IsOwnerOrReadOnly`** (named in the brief): with
`IsOwnerOrReadOnly` anyone logged in could read any URL's details (target, clicks,
countries) just by guessing its 7-character code. `IsOwner` keeps reads private
too: only the owner can see, change or delete a URL. Anyone can still follow the
public redirect `/<short_code>/`.

If Redis is down, redirects still work: the URL is read from the database and
the click is not counted (a warning is logged).

Redirects are cached for up to 1 hour; unknown codes are cached as "missing"
for 60 s, so repeats of a fake code skip the database. A change deletes the keys
on commit and again 5 s later.

Login and register are rate limited per IP. The IP is the connection's, not
`X-Forwarded-For`, so a faked header doesn't reset the limit; behind a proxy set
`NUM_PROXIES=1` in `.env`.

| Endpoint | Limit |
|---|---|
| login | 5 per minute per IP; 5 wrong passwords per 10 minutes per IP and email; 20 per email from any IP |
| register | 5 per 3 minutes per IP |

The per-email limit stops many IPs together from guessing one account's password.
Only wrong passwords count, and a right one clears them, so normal logins never
add up. **Trade-off:** after 5 wrong tries the email is blocked for 10 minutes,
for the owner too; that is the price of stopping guessing from many IPs.

If Redis is down, login and register return `503` instead of running with no
limit. **Why:** the limit protects passwords, so it fails closed: a few seconds
without login is safer than unlimited guessing. Redirects and the other APIs
keep working.

Analytics runs its three click queries (per day, by country, referrers) at the
same time, each in its own thread (`run_together`). **Why only there:** each
thread opens a new database connection (a few ms). That pays off for analytics,
whose GROUP BYs grow with a URL's clicks, but not for 1 ms lookups, so auth,
create checks, redirects, pagination and `/health/` run their queries one by one.

Clicks are buffered in RabbitMQ (the durable `clicks` queue, persistent messages),
not in web memory. RabbitMQ is also Celery's broker; Redis keeps only the cache,
revoked tokens and rate limits. The redirect publishes the click and returns at
once; with 20 or more waiting it sends `flush_clicks_task`, and Beat sends it every
5 s for quieter traffic. The task takes up to 100 clicks at a time, saves them in one
bulk insert, and only then acks them. If RabbitMQ is down, the request saves its own
click.

Nothing is lost: a worker that crashes before the ack leaves its clicks in the
queue for the next flush, and each click's `click_id` (UUID, made by the redirect)
stops a click saved twice from being counted twice. Set `RABBITMQ_USER` and
`RABBITMQ_PASSWORD` in `.env`; compose builds the broker URL from them.
