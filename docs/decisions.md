# Architecture decisions

Short ADR-style log. Each entry: decision, reason, tradeoff.

## 0001 — Stack

- **Backend:** Python 3.14, FastAPI, Pydantic v2, SQLAlchemy 2 + Alembic, `uv`.
  - Reason: reference code is Python/LangChain; FastAPI gives native async and SSE.
  - Tradeoff: LangChain moves fast; pin versions in `pyproject.toml` and `uv.lock`.
- **Frontend:** Vite + React + TypeScript, served by nginx in production.
  - Reason: single-page app that calls an API. Next.js adds a second server runtime with no benefit here.
  - Tradeoff: no server-side rendering; not needed for an authenticated-free single-user tool.
- **Database:** SQLite for local development, PostgreSQL in Docker Compose and production.
  - Reason: zero-setup local runs, production-like database for deployment.
  - Tradeoff: two dialects; the migration and checkpointer paths must be tested on both.
- **Models:** OpenAI for vision and chat; Tavily for web search.
  - Reason: matches reference code. Model names are environment configuration, not constants.

## 0002 — Ingredient flow is deterministic, not agentic

Flow: capture (text or image) → detect or parse → user confirms or corrects → recipe agent.

- Reason: the confirmation step must be reliable and testable. Detection and parsing are single structured-output calls, which are cheaper and easier to evaluate.
- Only recipe discovery runs a tool loop (web search).
- Tradeoff: two code paths instead of one general agent.

## 0003 — Source attribution is enforced in code

Every recipe source URL must appear in the search results returned during that run. A validator drops or flags any URL that does not.

- Reason: the model can invent URLs. Attribution must be verifiable, not trusted.
- Tradeoff: some valid recipes may lose a source and be marked `unsourced`.

## 0004 — Web content is untrusted

Search results can contain prompt injection. Mitigations: fence tool output in the prompt, truncate it, give the agent no write tools.

## 0005 — Suggest first, measures on demand

Suggestions need only ingredient names, so the app asks for no amounts up front. Choosing a recipe runs a second chat turn for its full ingredient list with measures and steps. The app asks for the user's amount only for recipe ingredients the user has and gave no amount for.

- Reason: most users cannot give counts, and a suggestion does not need them. Measures are only useful for the recipe the user picked.
- Tradeoff: choosing a recipe costs one more search turn. Amount matching is by name (case, spacing, plurals), so a differently named item is not matched. The app does not compute shortfalls; it shows the recipe measure and the user's amount side by side.

## Out of scope (for now)

Accounts and authentication (sessions are anonymous UUIDs), audio input, vector databases, microservices. Authentication is the first item for a multi-user version.
