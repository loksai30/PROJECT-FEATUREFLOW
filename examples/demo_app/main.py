from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Query
from pydantic_settings import BaseSettings, SettingsConfigDict

from featureflow_sdk import FeatureFlowClient


class DemoSettings(BaseSettings):
    api_url: str = "http://localhost:8000"
    demo_sdk_key: str = ""
    demo_sdk_key_file: str | None = None
    sdk_refresh_interval_seconds: float = 15
    sdk_max_stale_seconds: float = 300

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache
def _settings() -> DemoSettings:
    return DemoSettings()


def _sdk_key() -> str:
    key_file = _settings().demo_sdk_key_file
    if key_file:
        path = Path(key_file)
        if not path.is_file():
            raise FileNotFoundError(f"Configured demo SDK key file does not exist: {path}")
        return path.read_text(encoding="utf-8").strip()
    return _settings().demo_sdk_key


client: FeatureFlowClient | None = None


@asynccontextmanager
async def lifespan(_: FastAPI):
    global client
    key = _sdk_key()
    if key:
        settings = _settings()
        client = FeatureFlowClient(
            sdk_key=key,
            base_url=settings.api_url,
            refresh_interval_seconds=settings.sdk_refresh_interval_seconds,
            max_stale_seconds=settings.sdk_max_stale_seconds,
        )
        client.start()
    yield
    if client:
        client.close()


app = FastAPI(title="FeatureFlow Checkout Demo", lifespan=lifespan)


def _context(user_id: str, plan: str, country: str, employee: bool) -> dict[str, Any]:
    return {"user_id": user_id, "plan": plan, "country": country, "employee": employee}


@app.get("/demo/health")
def health() -> dict[str, Any]:
    if client is None:
        return {"status": "degraded", "reason": "DEMO_SDK_KEY is not configured"}
    sdk_status = client.get_client_status()
    return {"status": "ok" if sdk_status["healthy"] else "degraded", "sdk": sdk_status}


@app.get("/demo/checkout")
def checkout(
    user_id: str = Query(default="user-100", min_length=1, max_length=100),
    plan: str = Query(default="standard", max_length=50),
    country: str = Query(default="US", max_length=2),
) -> dict[str, Any]:
    context = _context(user_id, plan, country, False)
    if client and client.is_enabled("new_checkout", context, default=False):
        experience = "new"
    else:
        experience = "classic"
    return {
        "user": user_id,
        "experience": experience,
        "checkout": {"layout": "express" if experience == "new" else "standard"},
        "configuration_version": client.get_client_status()["configuration_version"]
        if client
        else None,
    }


@app.get("/demo/features")
def features(
    user_id: str = Query(default="user-100", min_length=1, max_length=100),
    plan: str = Query(default="standard", max_length=50),
    country: str = Query(default="US", max_length=2),
) -> dict[str, Any]:
    context = _context(user_id, plan, country, False)
    if not client:
        return {"available": False, "reason": "SDK key is not configured"}
    names = ("new_checkout", "new_search", "dark_mode", "free_shipping_banner")
    return {
        "available": True,
        "flags": {name: client.is_enabled(name, context, default=False) for name in names},
        "evaluations": {name: client.get_flag_details(name, context) for name in names},
    }


@app.get("/demo/configuration")
def configuration(
    user_id: str = Query(default="user-100", min_length=1, max_length=100),
    plan: str = Query(default="standard", max_length=50),
) -> dict[str, Any]:
    if not client:
        return {"available": False, "reason": "SDK key is not configured"}
    return {
        "available": True,
        "checkout": client.get_value(
            "checkout_configuration", {"user_id": user_id, "plan": plan}, default={}
        ),
    }
