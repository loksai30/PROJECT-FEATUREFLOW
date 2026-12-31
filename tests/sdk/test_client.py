import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import httpx

from featureflow_sdk import FeatureFlowClient


def snapshot_response(request: httpx.Request) -> httpx.Response:
    assert request.headers["authorization"] == "Bearer test-key"
    return httpx.Response(
        200,
        headers={"ETag": '"v1"'},
        json={
            "environment": "dev",
            "version": 1,
            "rollout_salt": "salt",
            "flags": {
                "on": {
                    "type": "BOOLEAN",
                    "enabled": True,
                    "default_value": True,
                    "rollout_percentage": None,
                    "rules": [],
                }
            },
        },
    )


def test_start_fetches_once_and_evaluations_are_local():
    requests = []

    def transport(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return snapshot_response(request)

    client = FeatureFlowClient(
        "test-key",
        "http://featureflow",
        http_client=httpx.Client(transport=httpx.MockTransport(transport)),
    )
    client.start()
    assert client.is_enabled("on", {"user_id": "u"}) is True
    assert client.is_enabled("on", {"user_id": "u"}) is True
    assert len(requests) == 1
    assert client.get_client_status()["configuration_version"] == 1
    client.close()


def test_304_refresh_preserves_snapshot_and_updates_status():
    calls = 0

    def transport(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return snapshot_response(request)
        assert request.headers["if-none-match"] == '"v1"'
        return httpx.Response(304)

    client = FeatureFlowClient(
        "test-key",
        "http://featureflow",
        http_client=httpx.Client(transport=httpx.MockTransport(transport)),
    )
    client.start()
    assert client.refresh_now()
    assert client.is_enabled("on", {"user_id": "u"})
    assert calls == 2
    client.close()


def test_failed_refresh_keeps_snapshot_and_surfaces_error():
    calls = 0

    def transport(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return snapshot_response(request)
        raise httpx.ConnectError("offline", request=request)

    client = FeatureFlowClient(
        "test-key",
        "http://featureflow",
        http_client=httpx.Client(transport=httpx.MockTransport(transport)),
    )
    client.start()
    assert not client.refresh_now()
    assert client.is_enabled("on", {"user_id": "u"})
    assert client.get_client_status()["last_error"]
    client.close()


def test_malformed_snapshot_does_not_replace_cache():
    calls = 0

    def transport(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return snapshot_response(request)
        return httpx.Response(200, json={"version": "bad", "flags": {}})

    client = FeatureFlowClient(
        "test-key",
        "http://featureflow",
        http_client=httpx.Client(transport=httpx.MockTransport(transport)),
    )
    client.start()
    assert not client.refresh_now()
    assert client.is_enabled("on", {"user_id": "u"})
    assert "missing required fields" in client.get_client_status()["last_error"]
    client.close()


def test_authentication_failure_is_visible_and_uses_default():
    client = FeatureFlowClient(
        "bad-key",
        "http://featureflow",
        http_client=httpx.Client(
            transport=httpx.MockTransport(lambda request: httpx.Response(401))
        ),
    )
    client.start()
    assert client.is_enabled("on", default=True) is True
    status = client.get_client_status()
    assert status["healthy"] is False
    assert "rejected" in status["last_error"]
    client.close()


def test_stale_snapshot_returns_caller_default():
    client = FeatureFlowClient(
        "test-key",
        "http://featureflow",
        max_stale_seconds=1,
        http_client=httpx.Client(transport=httpx.MockTransport(snapshot_response)),
    )
    client.start()
    client._last_success = datetime.now(UTC) - timedelta(seconds=2)
    details = client.get_flag_details("on", default=False)
    assert details["value"] is False
    assert details["reason"] == "unavailable_or_stale"
    client.close()


def test_concurrent_evaluations_use_local_snapshot():
    requests = []
    client = FeatureFlowClient(
        "test-key",
        "http://featureflow",
        http_client=httpx.Client(
            transport=httpx.MockTransport(
                lambda request: (requests.append(request), snapshot_response(request))[1]
            )
        ),
    )
    client.start()
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(
            pool.map(lambda number: client.is_enabled("on", {"user_id": str(number)}), range(200))
        )
    assert all(results)
    assert len(requests) == 1
    client.close()


def test_background_poller_refreshes_until_close():
    second_fetch = threading.Event()
    count = 0

    def transport(request: httpx.Request) -> httpx.Response:
        nonlocal count
        count += 1
        if count == 1:
            return snapshot_response(request)
        second_fetch.set()
        return httpx.Response(304)

    client = FeatureFlowClient(
        "test-key",
        "http://featureflow",
        refresh_interval_seconds=0.05,
        http_client=httpx.Client(transport=httpx.MockTransport(transport)),
    )
    client.start()
    assert second_fetch.wait(timeout=1)
    client.close()
    assert count >= 2
