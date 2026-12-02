# URL Shortener Microservices

Two Django services behind one API gateway (Traefik):

| Folder | Service | Port |
|---|---|---|
| [urlshortener-main-app](urlshortener-main-app/) | the URL shortener | 8000 |
| [url-preview](url-preview/) | page title, description and favicon | 8001 |

## API gateway

```mermaid
graph LR
    Client((Client)) --> Traefik(Traefik :80)
    Traefik -->|/api/v1/preview/| Preview(url-preview :8001)
    Traefik -->|everything else| Main(main app :8000)
```

Run both apps behind the gateway (each app reads its own `.env`):

```bash
cp .env.example .env              # COMPOSE_PROFILES=prod
docker compose up --build -d
```

| What | URL |
|---|---|
| Main app through the gateway | http://localhost/api/v1/urls/ , http://localhost/api/docs/ |
| Preview through the gateway | `POST` http://localhost/api/v1/preview/ |
| Traefik dashboard | http://localhost:8080 |

The gateway rate-limits every route: 100 requests a minute per IP, up to 20 at
once (`429` over that). The apps keep their own stricter limits (login, register).

Routes are Docker labels on each app's service, so adding a service means adding
labels, not editing the gateway. Run one profile at a time (`prod` or `dev`):
`web` and `web-dev` share the main route.
