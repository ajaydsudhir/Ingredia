# Ingredia

Multimodal AI personal chef. Give ingredients as text or a fridge/pantry photo, correct what the AI detected, get recipe suggestions, then pick one to see its ingredient measures and steps with source links.

- Architecture: [docs/architecture.md](docs/architecture.md)
- Decisions (ADRs): [docs/decisions.md](docs/decisions.md)
- Evaluation results and limits: [docs/evals.md](docs/evals.md)
- Deployment and security notes: [docs/deployment.md](docs/deployment.md)
- Operations: [docs/runbook.md](docs/runbook.md)

## Features

- Ingredients from free text or an uploaded photo (JPEG, PNG, WebP up to 5 MB).
- Review step: edit, remove, or add ingredients and set dietary notes and allergies before any recipe search. No amounts are asked for here.
- Recipe suggestions start automatically: up to 5 recipes with the ingredients they use, what is missing, and source links.
- Choosing a recipe fetches its full ingredient list with measures and steps. You are asked for an amount only for ingredients you have and gave no amount for, by typing it or from a photo.
- Recipe agent (LangChain + Tavily web search) returns only URLs that the search returned.
- Citations are checked: a recipe may only cite URLs that the search returned. Recipes without a valid source are marked `unsourced`.
- Allergy filter removes recipes that mention a listed allergen, with a note on the result.
- Streamed chat (Server-Sent Events) with search status, then recipe cards.
- Prometheus `/metrics`, JSON logs, optional LangSmith tracing, rate limits, security headers.

## Setup

### 1. Install the tools

| Tool | Version | Used for | Check |
|---|---|---|---|
| [uv](https://docs.astral.sh/uv/getting-started/installation/) | 0.13+ | Python version and backend dependencies | `uv --version` |
| Python 3.14 | 3.14.x | Backend runtime (uv installs it for you) | `uv python install 3.14` |
| Node.js | 22 LTS | Frontend build, tests and dev server | `node --version` |
| npm | ships with Node | Frontend dependencies | `npm --version` |
| GNU make | any | Runs the `Makefile` targets | `make --version` |
| Docker with Compose v2 | any | Full stack only (Postgres + nginx) | `docker compose version` |

Install uv:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Install Python 3.14 through uv. You do not need a system Python:

```bash
uv python install 3.14
```

**Node and `make`:** `make` runs its recipes with `/bin/sh` and inherits the `PATH` of the terminal you start it from. If `npm --version` works in that terminal but `make setup` fails with `npm: not found`, the Node install is not on that `PATH`. Put Node's `bin` directory on `PATH` in your shell profile, or link `node`, `npm` and `npx` into a directory that is already on `PATH` (for example `~/.local/bin`). Then open a new terminal.

### 2. Get the code and configure keys

```bash
git clone <your-repo-url> ingredia && cd ingredia
cp .env.example .env
```

Edit `.env` and set:

- `OPENAI_API_KEY` and `TAVILY_API_KEY` (required for parse, detect and chat)
- `POSTGRES_PASSWORD` (only for the Docker stack)

`.env` is git-ignored. Keep real keys there, not in the example file.

### 3. Install dependencies

```bash
make setup
```

This runs two steps:

- `uv sync` in `backend/`: creates `backend/.venv` with Python 3.14 and the exact versions in `backend/uv.lock`.
- `npm ci` in `frontend/`: installs the versions in `frontend/package-lock.json` into `frontend/node_modules`.

## Quickstart (local, SQLite)

```bash
make setup                           # once, see above
make migrate                         # creates backend/ingredia.db and its tables
make dev                             # API on http://localhost:8000 (keep this terminal open)
```

In a second terminal:

```bash
cd frontend && npm run dev           # UI on http://localhost:5173 (proxies /api to :8000)
```

Check the API: `curl localhost:8000/healthz` returns `{"status":"ok"}`.

## Troubleshooting setup

| Symptom | Fix |
|---|---|
| `npm: not found` from `make setup` | See the Node note above, then open a new terminal |
| `uv: command not found` | Install uv, then open a new terminal so it is on `PATH` |
| `Address already in use` on port 8000 | Another API process is running. Stop it, or find it with `ss -ltnp \| grep :8000` |
| `no such table: chef_sessions` | Run `make migrate` before `make dev` |
| Parse, detect or chat returns 503 | `OPENAI_API_KEY` or `TAVILY_API_KEY` is missing or empty in `.env`. Restart `make dev` after editing `.env` |

## Quickstart (Docker, Postgres)

```bash
cp .env.example .env                 # set OPENAI_API_KEY, TAVILY_API_KEY, POSTGRES_PASSWORD
make up                              # db + migrations + API + nginx-served UI
# then browse to http://localhost:8080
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

The API starts without keys. Model endpoints (parse, detect, chat) then return 503 until the required keys are set, and the server log records the exception type.

Model names are settings, not code. `make eval` compares models on the labelled cases in `backend/evals/cases.json`; see [docs/evals.md](docs/evals.md).

## API

Base path `/api/v1`. Errors use one shape: `{"error": {"code", "message", "details", "request_id"}}`.

```bash
# 1. create a session
curl -s -X POST localhost:8000/api/v1/sessions
# → {"id": "<session_id>", ...}

# 2a. parse text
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
