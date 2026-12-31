from functools import lru_cache
from typing import Any

import httpx
from pydantic_settings import BaseSettings, SettingsConfigDict


class DashboardSettings(BaseSettings):
    api_url: str = "http://localhost:8000"
    public_api_url: str | None = None
    dashboard_api_key: str = "development-only-change-me"
    demo_api_url: str = "http://localhost:8010"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache
def get_dashboard_settings() -> DashboardSettings:
    return DashboardSettings()


class APIClient:
    def __init__(self) -> None:
        settings = get_dashboard_settings()
        self.base_url = settings.api_url.rstrip("/")
        self.display_url = (settings.public_api_url or self.base_url).rstrip("/")
        self.api_key = settings.dashboard_api_key
        self.demo_url = settings.demo_api_url.rstrip("/")

    def request(self, method: str, path: str, **kwargs: Any) -> Any:
        response = httpx.request(
            method,
            f"{self.base_url}{path}",
            headers={"X-Admin-API-Key": self.api_key},
            timeout=10,
            **kwargs,
        )
        response.raise_for_status()
        return response.json() if response.content else {}
