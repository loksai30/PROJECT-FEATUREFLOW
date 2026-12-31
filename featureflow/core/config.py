from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "sqlite:///./featureflow.db"
    admin_api_key: str = "development-only-change-me"
    log_level: str = "INFO"
    sdk_refresh_interval_seconds: int = 15
    sdk_max_stale_seconds: int = 300

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
