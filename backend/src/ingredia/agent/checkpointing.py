import sqlite3
from typing import Any

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.checkpoint.sqlite import SqliteSaver
from psycopg import Connection
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from sqlalchemy.engine import make_url

# App types that may be restored from checkpoints. Anything else is refused by LangGraph.
SERDE = JsonPlusSerializer(
    allowed_msgpack_modules=[
        ("ingredia.agent.recipes", "RecipeSuggestions"),
        ("ingredia.agent.recipes", "Recipe"),
        ("ingredia.agent.recipes", "RecipeSource"),
    ]
)


def make_checkpointer(url: str) -> BaseCheckpointSaver[Any]:
    """Durable LangGraph checkpointer for the same database as the app.

    Conversation state is keyed by thread_id (the session id), so follow-up
    questions keep context across process restarts.
    """
    parsed = make_url(url)
    backend = parsed.get_backend_name()
    saver: BaseCheckpointSaver[Any]
    if backend == "sqlite":
        conn = sqlite3.connect(parsed.database or ":memory:", check_same_thread=False)
        saver = SqliteSaver(conn, serde=SERDE)
    elif backend == "postgresql":
        pool: ConnectionPool[Connection[dict[str, Any]]] = ConnectionPool(
            conninfo=parsed.set(drivername="postgresql").render_as_string(hide_password=False),
            kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
            open=True,
        )
        saver = PostgresSaver(pool, serde=SERDE)
    else:
        raise ValueError(f"Unsupported database for checkpointing: {backend}")
    saver.setup()
    return saver
