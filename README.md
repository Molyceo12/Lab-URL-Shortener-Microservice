# URL Shortener Microservices

Two Django services behind one API gateway (Traefik). Only the gateway's port 80
is published; the services, Postgres and Grafana are reachable only inside Docker.

| Folder | Service | Internal port |
|---|---|---|
| [urlshortener-main-app](urlshortener-main-app/) | the URL shortener | 8000 |
| [url-preview](url-preview/) | page title, description and favicon | 8001 |

## API gateway

```mermaid
graph LR
    Client((Client)) --> Traefik(Traefik :80)
    Traefik -->|/api/v1/preview/docs/ only| Preview(url-preview :8001)
    Main -->|http://preview:8001/api/v1/preview/| Preview
    Traefik -->|/grafana/| Grafana(Grafana :3000)
    Traefik -->|everything else| Main(main app :8000)
```

Run both apps behind the gateway (each app reads its own `.env`):

```bash
cp .env.example .env              # COMPOSE_PROFILES=prod
docker compose up --build -d
```

| What | URL |
|---|---|
| Main app (API, Swagger, admin, health) | http://localhost/api/v1/urls/ , http://localhost/api/docs/ , http://localhost/admin/ |
| Preview Swagger (the API itself is internal only) | http://localhost/api/v1/preview/docs/ |
| Grafana (its own login) | http://localhost/grafana/ |
| Traefik dashboard (login from `TRAEFIK_DASHBOARD_USERS`) | http://traefik.localhost/dashboard/ |
| Postgres | not published: `docker compose exec db psql -U <user> <db>` |

The gateway rate-limits the app routes: 100 requests a minute per IP, up to 20 at
once (`429` over that). The apps keep their own stricter limits (login, register).

The dashboard has no login of its own, so it stays locked until `.env` has a user:

```bash
docker run --rm httpd:2.4-alpine htpasswd -nbB admin <password>
# put the output in .env as TRAEFIK_DASHBOARD_USERS=..., with every $ doubled ($$)
```

Routes are Docker labels on each app's service, so adding a service means adding
labels, not editing the gateway. Run one profile at a time (`prod` or `dev`):
`web` and `web-dev` share the main route.

## Service-to-service auth

The main app calls the preview API with `Authorization: Bearer <JWT>`. The token is
signed **RS256** with the main app's private key, names `iss=main-app` and
`aud=preview`, and expires after 60 s; a new one is signed for every call (no refresh
token). The preview holds only the public key: it can check tokens, not make them.
Without a valid token the preview answers `403`; its Swagger docs stay public.

Make a key pair once (Git Bash) and print each key as one line for `.env`:

```bash
openssl genrsa -out private.pem 2048
openssl rsa -in private.pem -pubout -out public.pem
awk '{printf "%s\\n", $0}' private.pem; echo
awk '{printf "%s\\n", $0}' public.pem; echo
rm private.pem public.pem
```

- `urlshortener-main-app/.env` → `SERVICE_JWT_PRIVATE_KEY=...`
- `url-preview/.env` → `SERVICE_JWT_PUBLIC_KEY=...`

Keys are one-line PEM (`\n` for newlines) and never committed.
