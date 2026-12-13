import pathlib

import pytest

from ingredia.config import Settings
from ingredia.services import build_services


def test_build_services_wires_all_collaborators(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-test")
    settings = Settings(
        openai_api_key="sk-test",
        tavily_api_key="tvly-test",
        database_url=f"sqlite:///{tmp_path / 'svc.db'}",
        _env_file=None,
    )
    services = build_services(settings)
    assert services.chef_agent is not None
    assert services.text_parser is not None
    assert services.detector is not None
    assert services.max_upload_bytes == settings.max_upload_bytes
    checkpointer = services.chef_agent.checkpointer
    checkpointer.conn.close()
