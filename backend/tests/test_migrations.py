import pathlib

import pytest
from alembic.config import Config
from sqlalchemy import inspect

from alembic import command
from ingredia.db.engine import make_engine

BACKEND_DIR = pathlib.Path(__file__).resolve().parents[1]


def _alembic_config() -> Config:
    return Config(str(BACKEND_DIR / "alembic.ini"))


def test_migrations_upgrade_and_downgrade(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    url = f"sqlite:///{tmp_path / 'migrate.db'}"
    monkeypatch.setenv("DATABASE_URL", url)

    command.upgrade(_alembic_config(), "head")
    engine = make_engine(url)
    tables = set(inspect(engine).get_table_names())
    assert {"chef_sessions", "ingredients"} <= tables

    command.downgrade(_alembic_config(), "base")
    assert "chef_sessions" not in set(inspect(engine).get_table_names())
    engine.dispose()
