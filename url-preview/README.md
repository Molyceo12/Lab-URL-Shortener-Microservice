# URL Preview Service

Gives a page's **title, description and favicon** for the URL shortener.

## API

`POST /api/v1/preview/` — internal only (called by the main app inside Docker at
`http://preview:8001`), and needs the main app's service JWT (`Authorization: Bearer`).

```json
{"url": "https://example.com"}
→ {"title": "Example Domain", "description": "...", "favicon": "https://example.com/favicon.ico"}
```

Errors: `400` bad or private URL · `403` bad token · `415` not HTML · `502` fetch
failed · `503` domain keeps failing.

Docs: http://localhost/api/v1/preview/docs/

## How it works

- **SSRF guard:** private or local hosts are refused, on every redirect too.
- **Retries:** 3 attempts (0.5 s, 1 s) on connection errors, timeouts and 5xx.
- **Circuit breaker:** one per domain, state in its own Redis; 3 failures → 503 for 60 s.

## Run

From the repo root:

```bash
docker compose up --build -d                        # prod (default)
COMPOSE_PROFILES=dev docker compose up --build -d   # dev, reloads on change
```

`.env`: copy `.env.example` and set `SERVICE_JWT_PUBLIC_KEY`.
