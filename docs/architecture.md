# Architecture

```mermaid
flowchart LR
  UI["React SPA<br/>(Vite, TypeScript)"] -- "REST + SSE" --> API["FastAPI<br/>ingredia.api"]
  API --> VIS["Vision detector<br/>(image → DetectedIngredients)"]
  API --> PARSE["Text parser<br/>(text → DetectedIngredients)"]
  API --> AGENT["Chef agent<br/>(LangChain create_agent)"]
  AGENT --> TAV["Tavily web search"]
  VIS --> LLM["OpenAI chat model"]
  PARSE --> LLM
  AGENT --> LLM
  API --> DB[("SQLAlchemy<br/>SQLite dev / Postgres prod")]
  AGENT --> CKPT[("LangGraph checkpointer<br/>same database")]
```

## Request flow

1. `POST /api/v1/sessions` creates a session. The session id is also the agent `thread_id`.
2. `POST …/ingredients/parse` or `…/detect` returns candidate ingredients with confidence and source. Nothing is saved yet.
3. The user corrects the list in the UI. `PUT …/ingredients` saves the confirmed list, dietary notes, and allergies.
4. `POST …/chat` streams the agent run over SSE. It searches the web (at most 3 searches), then returns validated `RecipeSuggestions`. The UI calls it first for suggestions, then again for one chosen recipe, which fills `ingredients` with measures and `steps`.

Only step 4 uses a tool loop. Steps 2 and 3 are single structured-output calls, so they are cheap and testable without an agent loop. The human confirmation is a deterministic step, not an agent decision.

## Chat guarantees

- **Citations:** a recipe's source URLs must appear in that run's search results. Other URLs are dropped. A recipe with no valid source is marked `unsourced`.
- **Allergies:** recipes that name an allergen in title, uses, missing items, or full ingredient list are removed. Results carry an allergy note.
- **Untrusted web text:** search snippets are truncated and labelled as data in the prompt. The agent has no write tools.
- **Bounds:** 3 searches per turn, 5 results per search, 400 characters per snippet, 25 graph steps, 2 model retries.
- **Persistence:** conversation state is stored by the LangGraph checkpointer, so a follow-up question in the same session keeps context after a restart.

## Code map

| Path | Responsibility |
|---|---|
| `backend/src/ingredia/app.py` | App factory: middleware, error shape, routers, health and metrics |
| `backend/src/ingredia/config.py` | Typed settings from environment |
| `backend/src/ingredia/api/` | HTTP routes (sessions, ingredients, chat) and dependencies |
| `backend/src/ingredia/vision/` | Image validation and re-encoding, detector prompt |
| `backend/src/ingredia/parsing.py` | Text ingredient parser |
| `backend/src/ingredia/extraction.py` | Shared structured-output wrapper and error type |
| `backend/src/ingredia/agent/` | Chef agent, web search tool, recipe schema, citation and allergy policies, checkpointer |
| `backend/src/ingredia/db/` | Engine, models, repositories |
| `backend/src/ingredia/services.py` | Builds model clients and the agent from settings |
| `backend/src/ingredia/observability.py`, `ratelimit.py`, `logging_setup.py` | Metrics, rate limits, JSON logs |
| `backend/evals/` | Labelled cases and evaluation runner |
| `frontend/src/api/` | Typed client and SSE parser |
| `frontend/src/components/` | Input, review, chat, recipe card |
