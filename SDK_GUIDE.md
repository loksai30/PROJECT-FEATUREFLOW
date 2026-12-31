# Python SDK guide

## Install and initialize

The SDK is a standalone distribution in `featureflow_sdk/`:

```shell
pip install ./featureflow_sdk
```

Use a server-side environment SDK key; never put it in a public browser bundle.

```python
from featureflow_sdk import FeatureFlowClient

with FeatureFlowClient(
    sdk_key="environment-specific-sdk-key",
    base_url="http://localhost:8000",
    refresh_interval_seconds=15,
    max_stale_seconds=300,
) as client:
    enabled = client.is_enabled("new_checkout", {"user_id": "user-123"}, default=False)
```

`start()` performs the initial configuration fetch, then starts a daemon polling
thread. `close()` stops and joins the poller and closes an internally managed
HTTPX client. The context manager invokes both methods. Inject an `httpx.Client`
for tests or custom transport setup; the caller owns an injected client.

## Evaluation APIs

- `is_enabled(flag_key, context=None, default=False)` evaluates boolean flags
  and returns the supplied default if no usable snapshot/value exists.
- `get_value(flag_key, context=None, default=None)` supports JSON values.
- `get_flag_details(...)` includes value, reason, matched rule, bucket,
  threshold, configuration version, and explanation where applicable.
- `refresh_now()` forces conditional configuration retrieval and returns
  whether refresh succeeded.
- `get_client_status()` reports last successful refresh, version, cache
  availability/staleness, and the last error.

Evaluations use a local configuration snapshot and do not make HTTP requests.
The evaluation holds a reference to one snapshot while refresh atomically swaps
the reference, so concurrent application threads cannot see partial config.

## Refresh, outages, and defaults

The SDK sends `If-None-Match`; HTTP 304 refreshes its successful-contact time
without downloading a body. Network/authentication/invalid-response failures
leave the prior working snapshot intact and appear in `last_error`. The snapshot
remains eligible only up to `max_stale_seconds`; after that, caller defaults
are returned. With no successful fetch, defaults are used immediately.
Authentication failures therefore do not turn into a false healthy state.

Polling is not push. A connected client changes after a successful next poll;
an offline client may continue to use fresh cached configuration until its
staleness limit. Choose refresh and stale durations based on availability versus
kill-switch propagation needs.
