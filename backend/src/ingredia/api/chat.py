import json
import logging
import time
from collections.abc import AsyncIterator, Iterator
from typing import Annotated, Any

import anyio
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from langchain_core.messages import AIMessage, ToolMessage
from pydantic import BaseModel, Field

from ingredia.agent.chef import ChefError, chef_config, chef_messages, recipes_from_run
from ingredia.api.deps import SessionRepo, rate_limit
from ingredia.api.ingredients import get_services
from ingredia.services import Services

router = APIRouter(prefix="/api/v1/sessions/{session_id}/chat", tags=["chat"])
logger = logging.getLogger(__name__)
_DONE = object()


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


def sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def map_chunk(chunk: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """Translate one LangGraph stream chunk into client events. Unknown chunks are ignored."""
    events: list[tuple[str, dict[str, Any]]] = []
    if chunk["type"] == "messages":
        token, _metadata = chunk["data"]
        if isinstance(token, AIMessage) and token.text:
            events.append(("token", {"text": token.text}))
    elif chunk["type"] == "updates":
        for source, update in chunk["data"].items():
            messages = update.get("messages") if isinstance(update, dict) else None
            for message in messages if isinstance(messages, list) else []:
                if source == "model" and isinstance(message, AIMessage):
                    for call in message.tool_calls:
                        if call["name"] == "web_search":
                            query = str(call["args"].get("query", ""))
                            events.append(("tool_start", {"query": query}))
                elif isinstance(message, ToolMessage) and message.name == "web_search":
                    events.append(("tool_end", {}))
    return events


async def _event_stream(
    request: Request,
    services: Services,
    payload: dict[str, Any],
    thread_id: str,
    allergies: list[str] | None = None,
) -> AsyncIterator[str]:
    config = chef_config(thread_id)
    started = time.perf_counter()
    searches = 0
    # The agent is synchronous (SQLite checkpointer). Pull one chunk at a time in a worker
    # thread so the event loop stays free and a disconnect is noticed between chunks.
    chunks: Iterator[dict[str, Any]] = services.chef_agent.stream(
        payload, config, stream_mode=["messages", "updates"], version="v2"
    )
    try:
        while True:
            if await request.is_disconnected():
                return  # client went away: stop spending model calls
            chunk: Any = await anyio.to_thread.run_sync(next, chunks, _DONE)
            if chunk is _DONE:
                break
            for event, data in map_chunk(chunk):
                if event == "tool_start":
                    searches += 1
                yield sse(event, data)

        values = await anyio.to_thread.run_sync(services.chef_agent.get_state, config)
        recipes = recipes_from_run(values.values, allergies or [])
        yield sse("recipes", recipes.model_dump())
        yield sse("done", {})
        _log_turn(
            thread_id, started, searches, values.values.get("messages", []), len(recipes.recipes)
        )
    except ChefError as exc:
        logger.error("chef agent produced no recipes: %s", exc)
        yield sse("error", {"message": "Could not produce recipes. Please try again."})
    except Exception:
        logger.exception("chef agent run failed")
        yield sse("error", {"message": "Recipe agent failed. Please try again."})
    finally:
        close = getattr(chunks, "close", None)
        if close is not None:
            close()


def _log_turn(
    thread_id: str, started: float, searches: int, messages: list[Any], recipe_count: int
) -> None:
    usage = [m.usage_metadata for m in messages if isinstance(m, AIMessage) and m.usage_metadata]
    logger.info(
        "chat turn complete",
        extra={
            "ingredia": {
                "event": "chat_turn",
                "session_id": thread_id,
                "latency_ms": round((time.perf_counter() - started) * 1000),
                "searches": searches,
                "recipes": recipe_count,
                "input_tokens": sum(u["input_tokens"] for u in usage),
                "output_tokens": sum(u["output_tokens"] for u in usage),
            }
        },
    )


@router.post("", dependencies=[Depends(rate_limit("chat"))])
def chat(
    session_id: str,
    body: ChatRequest,
    request: Request,
    repo: SessionRepo,
    services: Annotated[Services, Depends(get_services)],
) -> StreamingResponse:
    chef_session = repo.get(session_id)
    if chef_session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    # Read ORM attributes now, while the database session is still open.
    # Amounts are optional. Pass the ones the user gave, so the chef can use them.
    names = [
        f"{row.name} ({row.quantity})" if row.quantity else row.name
        for row in chef_session.ingredients
    ]
    allergies = list(chef_session.allergies or [])
    if not names:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Confirm your ingredients before asking for recipes",
        )
    payload = {
        "messages": chef_messages(
            names, chef_session.dietary_notes, body.message, allergies=allergies
        )
    }
    return StreamingResponse(
        _event_stream(request, services, payload, session_id, allergies),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
