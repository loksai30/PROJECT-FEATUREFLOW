from __future__ import annotations

import threading
from datetime import UTC, datetime
from typing import Any

import httpx

from featureflow_sdk.evaluator import MAX_CONDITIONS, MAX_RULES, OPERATORS, evaluate_flag
from featureflow_sdk.exceptions import AuthenticationError, ConfigurationError


class FeatureFlowClient:
    """Fetch versioned config in the background and evaluate against local snapshots."""

    def __init__(
        self,
        sdk_key: str,
        base_url: str,
        refresh_interval_seconds: float = 15,
        max_stale_seconds: float = 300,
        timeout_seconds: float = 5,
        *,
        http_client: httpx.Client | None = None,
    ) -> None:
        if not sdk_key:
            raise ValueError("sdk_key must not be empty")
        if refresh_interval_seconds <= 0 or max_stale_seconds < 0:
            raise ValueError(
                "refresh interval must be positive and max stale duration non-negative"
            )
        self._sdk_key = sdk_key
        self._url = f"{base_url.rstrip('/')}/sdk/v1/config"
        self._interval = refresh_interval_seconds
        self._max_stale = max_stale_seconds
        self._http = http_client or httpx.Client(timeout=timeout_seconds)
        self._owns_http = http_client is None
        self._snapshot: dict[str, Any] | None = None
        self._etag: str | None = None
        self._state_lock = threading.Lock()
        self._refresh_lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._started = False
        self._closed = False
        self._last_success: datetime | None = None
        self._last_error: str | None = None

    def start(self) -> FeatureFlowClient:
        if self._closed:
            raise RuntimeError("A closed FeatureFlowClient cannot be restarted.")
        if self._started:
            return self
        self._started = True
        self.refresh_now()
        self._thread = threading.Thread(target=self._poll, name="featureflow-poller", daemon=True)
        self._thread.start()
        return self

    def close(self) -> None:
        self._closed = True
        self._stop.set()
        thread = self._thread
        if thread and thread is not threading.current_thread():
            thread.join(timeout=max(1.0, min(self._interval + 1, 10)))
        if self._owns_http:
            self._http.close()

    def refresh_now(self) -> bool:
        """Refresh atomically. Failures preserve the previous snapshot and are visible in status."""
        with self._refresh_lock:
            headers = {"Authorization": f"Bearer {self._sdk_key}"}
            if self._etag:
                headers["If-None-Match"] = self._etag
            try:
                response = self._http.get(self._url, headers=headers)
                if response.status_code == 304:
                    with self._state_lock:
                        self._last_success = datetime.now(UTC)
                        self._last_error = None
                    return True
                if response.status_code in (401, 403):
                    raise AuthenticationError("FeatureFlow rejected the environment SDK key.")
                response.raise_for_status()
                payload = response.json()
                self._validate_snapshot(payload)
                with self._state_lock:
                    self._snapshot = payload
                    self._etag = response.headers.get("ETag")
                    self._last_success = datetime.now(UTC)
                    self._last_error = None
                return True
            except (httpx.HTTPError, ValueError, ConfigurationError, AuthenticationError) as exc:
                with self._state_lock:
                    self._last_error = str(exc)
                return False

    @staticmethod
    def _validate_snapshot(payload: Any) -> None:
        if (
            not isinstance(payload, dict)
            or not isinstance(payload.get("version"), int)
            or isinstance(payload.get("version"), bool)
            or not isinstance(payload.get("flags"), dict)
            or not isinstance(payload.get("rollout_salt"), str)
        ):
            raise ConfigurationError("Configuration response is missing required fields.")
        for key, config in payload["flags"].items():
            if (
                not isinstance(key, str)
                or not isinstance(config, dict)
                or config.get("type") not in {"BOOLEAN", "JSON"}
                or not isinstance(config.get("enabled"), bool)
                or not isinstance(config.get("rules", []), list)
            ):
                raise ConfigurationError("Configuration contains an invalid flag entry.")
            if config["type"] == "BOOLEAN" and not isinstance(config.get("default_value"), bool):
                raise ConfigurationError("Boolean flag configuration has a non-boolean default.")
            percentage = config.get("rollout_percentage")
            if percentage is not None and (
                isinstance(percentage, bool)
                or not isinstance(percentage, int | float)
                or not 0 <= percentage <= 100
            ):
                raise ConfigurationError("Configuration contains an invalid rollout percentage.")
            rules = config.get("rules", [])
            if len(rules) > MAX_RULES:
                raise ConfigurationError("Configuration has more than 100 rules for a flag.")
            for rule in rules:
                if (
                    not isinstance(rule, dict)
                    or not isinstance(rule.get("name"), str)
                    or not isinstance(rule.get("priority"), int)
                    or isinstance(rule.get("priority"), bool)
                    or not isinstance(rule.get("enabled"), bool)
                    or not isinstance(rule.get("conditions"), list)
                    or len(rule["conditions"]) > MAX_CONDITIONS
                ):
                    raise ConfigurationError("Configuration contains a malformed targeting rule.")
                rule_percentage = rule.get("rollout_percentage")
                if rule_percentage is not None and (
                    isinstance(rule_percentage, bool)
                    or not isinstance(rule_percentage, int | float)
                    or not 0 <= rule_percentage <= 100
                ):
                    raise ConfigurationError("Configuration contains an invalid rule rollout.")
                for condition in rule["conditions"]:
                    if (
                        not isinstance(condition, dict)
                        or not isinstance(condition.get("attribute"), str)
                        or condition.get("operator") not in OPERATORS
                    ):
                        raise ConfigurationError("Configuration contains an invalid condition.")
                if (
                    config["type"] == "BOOLEAN"
                    and rule.get("result_value") is not None
                    and not isinstance(rule["result_value"], bool)
                ):
                    raise ConfigurationError("Boolean rule has a non-boolean result.")

    def _poll(self) -> None:
        while not self._stop.wait(self._interval):
            self.refresh_now()

    def _usable_snapshot(self) -> dict[str, Any] | None:
        with self._state_lock:
            snapshot = self._snapshot
            refreshed = self._last_success
        if snapshot is None or refreshed is None:
            return None
        age = (datetime.now(UTC) - refreshed).total_seconds()
        return snapshot if age <= self._max_stale else None

    def is_enabled(
        self,
        flag_key: str,
        context: dict[str, Any] | None = None,
        default: bool = False,
    ) -> bool:
        result = self.get_flag_details(flag_key, context, default)
        value = result["value"]
        return value if isinstance(value, bool) else default

    def get_value(
        self,
        flag_key: str,
        context: dict[str, Any] | None = None,
        default: Any = None,
    ) -> Any:
        return self.get_flag_details(flag_key, context, default)["value"]

    def get_flag_details(
        self,
        flag_key: str,
        context: dict[str, Any] | None = None,
        default: Any = False,
    ) -> dict[str, Any]:
        snapshot = self._usable_snapshot()
        if snapshot is None:
            return {
                "value": default,
                "reason": "unavailable_or_stale",
                "explanation": (
                    "No sufficiently fresh configuration is cached; caller default returned."
                ),
            }
        details = evaluate_flag(
            flag_key=flag_key,
            flag=snapshot["flags"].get(flag_key),
            context=context,
            default=default,
            salt=snapshot["rollout_salt"],
        )
        details["version"] = snapshot["version"]
        return details

    def get_client_status(self) -> dict[str, Any]:
        with self._state_lock:
            snapshot = self._snapshot
            refreshed = self._last_success
            error = self._last_error
        age = (datetime.now(UTC) - refreshed).total_seconds() if refreshed else None
        stale = snapshot is None or age is None or age > self._max_stale
        return {
            "started": self._started,
            "healthy": (
                snapshot is not None and refreshed is not None and not stale and error is None
            ),
            "last_successful_refresh": refreshed.isoformat() if refreshed else None,
            "configuration_version": snapshot.get("version") if snapshot else None,
            "cache_available": snapshot is not None,
            "cache_stale": stale,
            "last_error": error,
        }

    def __enter__(self) -> FeatureFlowClient:
        return self.start()

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()
