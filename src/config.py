from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    app_name: str = "AndesBridge FX Invoice API"
    environment: str = "development"
    api_key: str = Field(..., min_length=16)
    db_path: str = "data/fx_invoices.db"
    fx_api_base_url: str = "https://open.er-api.com/v6/latest"
    fx_timeout_seconds: float = 5.0
    fx_cache_ttl_seconds: int = 600
    log_level: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def resolved_db_path(self) -> Path:
        path = Path(self.db_path)
        return path if path.is_absolute() else BASE_DIR / path


@lru_cache
def get_settings() -> Settings:
    return Settings()