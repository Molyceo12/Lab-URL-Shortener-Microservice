"""Settings shared by every environment.

Secrets and per-machine values come from environment variables or a ``.env``
file (see ``.env.example``), never from the code.
"""

import os
from datetime import timedelta
from pathlib import Path

import decouple
import dj_database_url
from celery.schedules import crontab
from decouple import Csv
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent.parent

# The app factory can name the file, e.g. ".env.dev"; without one decouple finds
# ".env" by itself. Real environment variables still win over the file.
_ENV_FILE = os.environ.get("ENV_FILE")
config = (
    decouple.Config(decouple.RepositoryEnv(str(BASE_DIR / _ENV_FILE)))
    if _ENV_FILE
    else decouple.config
)

# No default: the app must not start with a guessable key.
SECRET_KEY: str = config("SECRET_KEY")
# It signs the JWTs (HS256); a short key can be brute-forced, then tokens can be faked.
if len(SECRET_KEY) < 32:
    raise ImproperlyConfigured("SECRET_KEY must be at least 32 characters.")
DEBUG = False
ALLOWED_HOSTS: list[str] = config("ALLOWED_HOSTS", default="localhost", cast=Csv())
# Prometheus calls the app by its Docker service name.
ALLOWED_HOSTS += ["web", "web-dev"]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    "django_prometheus",
    "rest_framework_simplejwt.token_blacklist",
    "shortener",
    "accounts",
]

MIDDLEWARE = [
    # First and last: they time every request and count it by view and status.
    "django_prometheus.middleware.PrometheusBeforeMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django_prometheus.middleware.PrometheusAfterMiddleware",
]

# Prometheus sends it as "Authorization: Bearer <token>"; empty = /metrics refused.
METRICS_TOKEN: str = config("METRICS_TOKEN", default="")

ROOT_URLCONF = "url_shortener.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "url_shortener.wsgi.application"

# One URL holds every database setting: Docker sets a postgres:// URL,
# without one the app uses a local SQLite file.
# Each worker keeps its connection for 60 s instead of opening one per request;
# health checks replace it if the database dropped it.
DATABASES = {
    "default": dj_database_url.parse(
        config("DATABASE_URL", default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}"),
        conn_max_age=60,
        conn_health_checks=True,
    )
}

# Our own user (accounts/models/user.py): email login, tier.
AUTH_USER_MODEL = "accounts.User"

# Folder with MaxMind's GeoLite2-City.mmdb; empty means clicks get no country/city.
GEOIP_PATH: str = config("GEOIP_PATH", default="")

# Password of the seed_dev user; empty means that user can't log in.
SEED_USER_PASSWORD: str = config("SEED_USER_PASSWORD", default="")

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": f"django.contrib.auth.password_validation.{name}"}
    for name in (
        "UserAttributeSimilarityValidator",
        "MinimumLengthValidator",
        "CommonPasswordValidator",
        "NumericPasswordValidator",
    )
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Print logs (and server error tracebacks) to the console, also with DEBUG off,
# so `docker compose logs web` shows them.
# Also saved to logs/app.log: 5 MB per file, the last 3 files kept.
# One JSON object per line, so log tools can filter by level, logger or extra fields.
LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(exist_ok=True)
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {
            "()": "pythonjsonlogger.json.JsonFormatter",
            "fmt": "{asctime}{levelname}{name}{message}",
            "style": "{",
        }
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "json"},
        # Gunicorn workers, the Celery worker and beat share this file. A plain
        # RotatingFileHandler lets each rotate it alone and lose lines; this one
        # locks the file so only one process rotates at a time.
        "file": {
            "class": "concurrent_log_handler.ConcurrentRotatingFileHandler",
            "filename": LOG_DIR / "app.log",
            "maxBytes": 5 * 1024 * 1024,
            "backupCount": 3,
            "formatter": "json",
            "encoding": "utf-8",
        },
    },
    "root": {"handlers": ["console", "file"], "level": "INFO"},
    "loggers": {
        # Django logs every 4xx as "Unauthorized: /path"; our own warnings say more.
        "django.request": {"level": "ERROR"},
    },
}

# drf-spectacular builds the OpenAPI schema shown at /api/docs/.
REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "accounts.authentication.RevocableJWTAuthentication"
    ],
    # Every API needs a token; open views say permission_classes = [AllowAny].
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    # JSON only (no browsable HTML pages).
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "EXCEPTION_HANDLER": "url_shortener.exceptions.handler.json_exception_handler",
    # Lists come in pages: {"count", "next", "previous", "results"}.
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    # Only views with a throttle_scope are limited, per IP; counts are in the
    # ``throttle`` cache. Login is also limited per email (LoginEmailThrottle).
    "DEFAULT_THROTTLE_CLASSES": ["url_shortener.utils.throttles.ScopedMinutesThrottle"],
    "DEFAULT_THROTTLE_RATES": {
        "login": "5/min",
        "login_email": "5/10min",
        "register": "5/3min",
        "redirect": "30/min",
        "refresh": "20/min",
        "logout": "30/min",
        "upgrade": "10/min",
        "urls": "10/min",
    },
    # Proxies in front of Gunicorn: 0 → the socket IP; X-Forwarded-For can be faked.
    "NUM_PROXIES": config("NUM_PROXIES", default=0, cast=int),
}
# Redis holds short URL lookups and rate limit counts, shared by every Gunicorn worker.
# Rate limits use the ``throttle`` alias, which fails closed instead.
# If Redis is down, short-URL cache helpers catch errors and trip a circuit breaker:
# redirects read the database, and the click is lost.
# Give up on Redis after 1 s, so a down Redis can't hold a request for long.
REDIS_TIMEOUTS = {"SOCKET_CONNECT_TIMEOUT": 1, "SOCKET_TIMEOUT": 1}
CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": config("REDIS_URL", default="redis://localhost:6380/0"),
        "OPTIONS": {
            "SERIALIZER": "django_redis.serializers.json.JSONSerializer",
            **REDIS_TIMEOUTS,
        },
    },
    "throttle": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": config("REDIS_URL", default="redis://localhost:6380/0"),
        "OPTIONS": {
            "SERIALIZER": "django_redis.serializers.json.JSONSerializer",
            **REDIS_TIMEOUTS,
        },
    },
}

# Other services, through Traefik's internal entrypoint: it finds them in Consul.
PREVIEW_SERVICE_URL = config("PREVIEW_SERVICE_URL")

# Calls to other services carry a short-lived RS256 JWT signed with this key.
# One-line PEM in .env, with \n for newlines.
SERVICE_NAME = "main-app"
SERVICE_JWT_PRIVATE_KEY = config("SERVICE_JWT_PRIVATE_KEY", default="").replace(
    "\\n", "\n"
)
SERVICE_TOKEN_TTL = 60  # seconds

# Celery's tasks and the click queue live in RabbitMQ (durable queues, persistent
# messages). Give up after 1 s, so a down broker can't hold a redirect.
CELERY_BROKER_URL = config(
    "CELERY_BROKER_URL", default="amqp://guest:guest@localhost:5672//"
)
CELERY_BROKER_CONNECTION_TIMEOUT = 1
# A task is removed from the queue only after it finishes: a crashed worker's
# task goes back to the queue for another worker. One task at a time per worker.
CELERY_TASK_ACKS_LATE = True
CELERY_TASK_REJECT_ON_WORKER_LOST = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TIMEZONE = TIME_ZONE
# Celery replaces the root logger's handlers by default; keep ours (JSON + app.log).
CELERY_WORKER_HIJACK_ROOT_LOGGER = False
CELERY_BEAT_SCHEDULE = {
    # Clicks wait in the RabbitMQ "clicks" queue; this saves what's left under 20.
    "flush-clicks": {
        "task": "shortener.tasks.flush_clicks_task",
        "schedule": 5.0,
    },
    "archive-expired-urls": {
        "task": "shortener.tasks.archive_expired_urls",
        "schedule": crontab(hour=0, minute=0),
    },
}

# A short access token limits the harm of a stolen one; the refresh token gets a new
# access token without logging in again.
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=5),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=1),
    # Each refresh token works once: refreshing returns a new one and bans the old.
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
}
SPECTACULAR_SETTINGS = {
    "TITLE": "URL Shortener API",
    "DESCRIPTION": "Turn a long URL into a short code and redirect it back.",
    "VERSION": "1.0.0",
}
