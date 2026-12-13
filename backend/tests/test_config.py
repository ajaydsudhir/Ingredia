import pytest
from pydantic import ValidationError

from ingredia.config import Settings


def test_missing_required_keys_fail_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    with pytest.raises(ValidationError, match="openai_api_key"):
        Settings(_env_file=None)


def test_defaults_and_env_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-test")
    monkeypatch.setenv("CHEF_MODEL", "gpt-test")
    settings = Settings(_env_file=None)
    assert settings.chef_model == "gpt-test"
    assert settings.vision_model == "gpt-5.4-mini"
    assert settings.max_upload_bytes == 5 * 1024 * 1024


def test_secrets_are_masked_in_repr(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-super-secret")
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-super-secret")
    settings = Settings(_env_file=None)
    rendered = repr(settings)
    assert "sk-super-secret" not in rendered
    assert "tvly-super-secret" not in rendered
    assert settings.openai_api_key.get_secret_value() == "sk-super-secret"
