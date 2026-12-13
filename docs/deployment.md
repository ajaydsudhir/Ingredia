# Deployment and security

## Security controls

| Control | Where | Notes |
|---|---|---|
| Secrets from environment only | `backend/src/ingredia/config.py` | Keys are `SecretStr` and never logged. `.env` is git-ignored. |
| Upload checks | `vision/images.py` | Format is sniffed from content, not the file name. Size is capped at `MAX_UPLOAD_BYTES`. Metadata (including GPS) is removed by re-encoding. |
| Rate limits | `ratelimit.py`, `api/deps.py` | Per client IP, per minute: parse 30, detect 10, chat 20. Returns 429. |
| CORS allow-list | `app.py` | Only origins in `CORS_ORIGINS` (default `http://localhost:5173`). |
| Security headers | `app.py` | `nosniff`, `frame-ancestors`/`X-Frame-Options: DENY`, `no-referrer`, and a strict Content-Security-Policy for the API. |
| Untrusted web text | `agent/tools.py`, `agent/prompts.py` | Search results are JSON data and the prompt says never to follow them. Only URLs returned by search can be cited. |
| Citation check | `agent/recipes.py` | A cited URL that search did not return is removed, and the recipe is marked `unsourced`. |
| Allergy filter | `agent/recipes.py` | Done in code, not by the model: recipes that mention an allergen are removed. |
| Safe links | `frontend/src/lib/url.ts` | Only `http:` and `https:` links are rendered as anchors. |
| Chat cost bound | `agent/chef.py` | At most 3 searches per turn and a recursion limit of 25 steps. |

## Known limits (read before deploying)

- **Rate limits are in memory, per process.** Two replicas each allow the full limit. For more than one replica, move the counters to Redis.
- **Client IP** comes from the socket. Behind a reverse proxy, run uvicorn with `--proxy-headers` and trust only your proxy, or every user shares one bucket.
- **No authentication.** Sessions are anonymous UUIDs. Anyone who learns a session id can read it. Add auth before real multi-user use.
- **The allergy filter** checks recipe names and ingredient names only. It is not a substitute for reading labels, and the response says so.
- **Prompt injection is mitigated, not solved.** The code-level guarantees (citation check, allergy filter, bounded searches, no write tools) hold regardless of what the model does.

## Observability

- **Metrics:** `GET /metrics` (Prometheus text format). Counters and latency are labelled by route template, so `/api/v1/sessions/{session_id}` stays one series.
- **Logs:** one JSON object per line on stdout. A `chat_turn` event records latency, number of web searches, recipe count, and input/output tokens. Cost is not computed, because model prices change and must be checked against the provider's current price list.
- **Tracing (opt-in, off by default):** LangChain sends traces to LangSmith when you set `LANGSMITH_TRACING=true` and `LANGSMITH_API_KEY`. No code change is needed.
- **Health:** `GET /healthz` (process is up) and `GET /readyz` (database answers `SELECT 1`, else 503).

## Deploying on one host (verified path)

This is the path tested locally with Docker Compose. Other hosts are not verified.

1. **Prerequisites:** Docker with Compose v2, and a domain with TLS (terminate TLS in a reverse proxy in front of port 8080).
2. **Configure** a `.env` file next to `docker-compose.yml`. Do not commit it.

   ```bash
   OPENAI_API_KEY=...
   TAVILY_API_KEY=...
   POSTGRES_PASSWORD=<long random value>
   ```

3. **Start:** `docker compose up -d --build` (or `make up`). Migrations run when the backend container starts.
4. **Check:** `curl -s localhost:8080/api/v1/sessions -X POST` returns a session, and `docker compose ps` shows `backend` as healthy.
5. **Update:** pull the new code, then `docker compose up -d --build`. The database volume `pgdata` persists.
6. **Back up:** `docker compose exec db pg_dump -U ingredia ingredia > backup.sql`.

**Behind a reverse proxy:** the backend trusts `X-Forwarded-For` from any address (`--forwarded-allow-ips='*'`), which is safe only because port 8000 is not published. Keep it that way.

## Published images

Pushing a tag such as `v0.1.0` runs `.github/workflows/release.yml`. It publishes `ghcr.io/<owner>/ingredia-backend` and `ghcr.io/<owner>/ingredia-frontend`. The workflow was checked with `actionlint` but has not yet run against GHCR.
