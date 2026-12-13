# Ingredia

Multimodal AI personal chef. Give ingredients as text or a fridge/pantry photo, correct what the AI detected, then get recipes with cooking steps and source links.

Built from the LangChain Academy Module 1 "Personal Chef" example. The course notebooks were replaced by a typed FastAPI backend, a React frontend, and tests.

- Architecture: [docs/architecture.md](docs/architecture.md)
- Decisions (ADRs): [docs/decisions.md](docs/decisions.md)
- Evaluation results and limits: [docs/evals.md](docs/evals.md)
- Deployment and security notes: [docs/deployment.md](docs/deployment.md)
- Operations: [docs/runbook.md](docs/runbook.md)

## Features

- Ingredients from free text or an uploaded photo (JPEG, PNG, WebP up to 5 MB).
- Review step: edit, remove, or add ingredients and set dietary notes and allergies before any recipe search.
- Recipe agent (LangChain + Tavily web search) returns up to 5 recipes with the ingredients they use, what is missing, steps, and source links.
- Citations are checked: a recipe may only cite URLs that the search returned. Recipes without a valid source are marked `unsourced`.
- Allergy filter removes recipes that mention a listed allergen, with a note on the result.
- Streamed chat (Server-Sent Events) with search status, then recipe cards.
- Prometheus `/metrics`, JSON logs, optional LangSmith tracing, rate limits, security headers.

## Prerequisites

- Python 3.14 (managed by `uv`; the repo pins `.python-version`)
- [uv](https://docs.astral.sh/uv/) 0.13+
- Node.js 22 LTS and npm
- Docker with Compose v2 (only for the full stack)
- An OpenAI API key and a Tavily API key

## Quickstart (local, SQLite)

```bash
git clone <your-repo-url> ingredia && cd ingredia
cp .env.example .env                 # then set OPENAI_API_KEY and TAVILY_API_KEY
make setup                           # uv sync + npm ci
make migrate                         # creates ./backend/ingredia.db
make dev                             # API on http://localhost:8000
```

In a second terminal:

```bash
cd frontend && npm run dev           # UI on http://localhost:5173 (proxies /api to :8000)
```

## Quickstart (Docker, Postgres)

```bash
cp .env.example .env                 # set OPENAI_API_KEY, TAVILY_API_KEY, POSTGRES_PASSWORD
make up                              # db + migrations + API + nginx-served UI
open http://localhost:8080
make down                            # stop and delete the database volume
```

`docker compose` refuses to start without `POSTGRES_PASSWORD`.

## Configuration

The backend reads settings from environment variables, or from a `.env` file in the repo root. Never commit real keys.

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `OPENAI_API_KEY` | yes | — | Vision and chat models |
| `TAVILY_API_KEY` | yes | — | Web search for recipes |
| `CHEF_MODEL` | no | `gpt-5.4-mini` | Recipe agent model |
| `VISION_MODEL` | no | `gpt-5.4-mini` | Ingredient detection model |
| `DATABASE_URL` | no | `sqlite:///./ingredia.db` | SQLAlchemy URL (`postgresql+psycopg://…` in Docker) |
| `MAX_UPLOAD_BYTES` | no | `5242880` | Maximum image upload size |
| `LOG_LEVEL` | no | `INFO` | Log level |
| `CORS_ORIGINS` | no | `http://localhost:5173` | Comma-separated allowed browser origins |
| `POSTGRES_PASSWORD` | Docker only | — | Password for the `db` service |
| `LANGSMITH_TRACING` | no | off | Set `true` with `LANGSMITH_API_KEY` to trace agent runs |

Missing required keys stop startup with a validation error that names the missing field.

Model names are settings, not code. `make eval` compares models on the labelled cases in `backend/evals/cases.json`; see [docs/evals.md](docs/evals.md).

## API

Base path `/api/v1`. Errors use one shape: `{"error": {"code", "message", "details", "request_id"}}`.

```bash
# 1. create a session
curl -s -X POST localhost:8000/api/v1/sessions
# → {"id": "<session_id>", ...}

# 2a. detect from text
curl -s -X POST localhost:8000/api/v1/sessions/<session_id>/ingredients/parse \
  -H 'Content-Type: application/json' -d '{"text": "chicken thighs, rice, half an onion"}'

# 2b. detect from a photo
curl -s -X POST localhost:8000/api/v1/sessions/<session_id>/ingredients/detect \
  -F "file=@fridge.jpg"

# 3. confirm (corrected) ingredients
curl -s -X PUT localhost:8000/api/v1/sessions/<session_id>/ingredients \
  -H 'Content-Type: application/json' \
  -d '{"items": [{"name": "chicken thigh"}, {"name": "rice"}], "allergies": ["peanut"]}'

# 4. chat (Server-Sent Events: token, tool_start, tool_end, recipes, done, error)
curl -N -X POST localhost:8000/api/v1/sessions/<session_id>/chat \
  -H 'Content-Type: application/json' -d '{"message": "What can I cook tonight?"}'
```

Other endpoints: `GET /api/v1/sessions/{id}`, `GET /api/v1/sessions/{id}/ingredients`, `GET /healthz`, `GET /readyz`, `GET /metrics`. Interactive docs at `http://localhost:8000/docs` while `make dev` runs.

Chat returns 409 until ingredients are confirmed.

## Testing and checks

```bash
make lint        # ruff (backend), oxlint (frontend)
make typecheck   # mypy strict (backend), tsc (frontend)
make test        # pytest with 80% coverage gate, vitest
make eval        # live model evaluation (needs keys; costs API calls)
```

Backend tests use fake chat models and a temporary SQLite database. No test calls OpenAI or Tavily. The Postgres checkpointer test runs only when `TEST_POSTGRES_URL` is set. Live model behaviour is covered only by `make eval`, not by the unit tests.

## Commit convention

[Conventional Commits](https://www.conventionalcommits.org/): `type(scope): summary`, e.g. `feat(vision): validate uploaded images`.

## Credits

Recipe-agent design from LangChain Academy, Module 1 "Personal Chef".
