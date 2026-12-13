from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_DATABASE_URL = "sqlite:///./ingredia.db"


class Settings(BaseSettings):
    """Runtime configuration, read from environment variables or the repo-root .env."""

    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

    openai_api_key: SecretStr
    tavily_api_key: SecretStr
    chef_model: str = "gpt-5.4-mini"
    vision_model: str = "gpt-5.4-mini"
    database_url: str = DEFAULT_DATABASE_URL
    max_upload_bytes: int = Field(default=5 * 1024 * 1024, gt=0)
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
