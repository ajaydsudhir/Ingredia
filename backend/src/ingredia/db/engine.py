import os
from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.pool import NullPool

from ingredia.config import DEFAULT_DATABASE_URL


def database_url() -> str:
    """Database URL from the environment. Migrations use this so they need no API keys."""
    return os.environ.get("DATABASE_URL") or DEFAULT_DATABASE_URL


def make_engine(url: str) -> Engine:
    if url.startswith("sqlite"):
        # SQLite connections are cheap. NullPool closes each one on release instead of leaking.
        engine = create_engine(url, connect_args={"check_same_thread": False}, poolclass=NullPool)

        @event.listens_for(engine, "connect")
        def _enable_foreign_keys(dbapi_connection: Any, _record: Any) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        return engine
    return create_engine(url, pool_pre_ping=True)
