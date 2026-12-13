# Runbook

## Health

| Check | Healthy | Unhealthy meaning |
|---|---|---|
| `GET /healthz` | 200 | Process is up |
| `GET /readyz` | 200 | Database answers `SELECT 1`. 503 means DB unreachable. |
| `docker compose ps` | `backend` healthy | Same check as `/readyz` |
| `GET /metrics` | Prometheus text | `ingredia_http_requests_total`, `ingredia_http_request_seconds` |

## Common failures

| Symptom | Likely cause | Action |
|---|---|---|
| Parse, detect or chat returns 503 | Required env var missing (the API itself still starts) | Set `OPENAI_API_KEY` and `TAVILY_API_KEY` in `.env`, then restart |
| `503 Model services are not configured` | Settings failed to load (missing or invalid key) | Check `.env`; the log line `model services could not be built` gives the exception type |
| `502` on parse or detect | Model call failed or timed out | Check OpenAI status and key; retry |
| `429` | Per-IP limit reached (parse 30, detect 10, chat 20 per minute) | Wait a minute; tune in `app.py` if needed |
| `413` / `415` / `422` on detect | File too large, wrong type, or not decodable | Use JPEG, PNG, or WebP under 5 MB |
| Chat stops with `error` event | Model or search failure, or recursion limit | Read the `chat_turn` or error log line; retry |
| `409` on chat | No confirmed ingredients yet | Call `PUT …/ingredients` first |
| `no such table` | Migrations not applied | `make migrate` (local) or restart `backend` (Docker runs them) |
| Compose refuses to start | `POSTGRES_PASSWORD` unset | Set it in `.env` |

## Logs

Logs are JSON on stdout. Useful events:

- `chat_turn`: `latency_ms`, `searches`, `recipes`, input and output tokens (no cost estimate).
- Error responses include `request_id`, so a user report can be matched to logs.

The app logs event names, counts, and timings, not prompt or ingredient text. Exception tracebacks can include model or provider error text, so review logs before sharing them.

## Operations

- **Migrate:** `make migrate` locally. In Docker, the backend runs `alembic upgrade head` on start.
- **Backup (Docker):** `docker compose exec db pg_dump -U ingredia ingredia > backup.sql`
- **Reset local data:** delete `backend/ingredia.db` and run `make migrate`.
- **Reset Docker data:** `make down` deletes the `pgdata` volume. Back up first.
- **Rotate keys:** change `OPENAI_API_KEY` or `TAVILY_API_KEY` in `.env`, then `docker compose up -d` (Docker) or restart `make dev`.

## Known limits

- Rate limits are per process and in memory. Several API replicas would each have their own limit.
- The API trusts `X-Forwarded-For` from any address. Do not publish port 8000 directly.
- There is no authentication. Session ids are unguessable UUIDs, but anyone who has one can use it.
- Allergy filtering is keyword-based. It can miss a dish that uses an allergen under another name.
- Prompt injection is mitigated, not solved. See [decisions.md](decisions.md) 0004.
