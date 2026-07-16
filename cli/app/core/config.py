from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class CLISettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="QP_", extra="ignore")

    api_base_url: str = "http://localhost:8000/api/v1"
    api_token: str | None = None
    request_timeout: float = 10.0
    config_path: Path = Path.home() / ".config" / "qp" / "config.toml"
    plugins_enabled: bool = True


@lru_cache(maxsize=1)
def get_settings() -> CLISettings:
    return CLISettings()
