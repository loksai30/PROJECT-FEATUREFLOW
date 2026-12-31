# FeatureFlow architecture

## Components and trust boundaries

FeatureFlow is a small, single-workspace control plane with four runtime
components:

- **FastAPI control plane:** owns management APIs, validation, key lifecycle,
  configuration serialization, evaluation preview, audit, and revision flows.
  Management requests use `X-Admin-API-Key`; SDK requests use an environment-
  scoped bearer credential.
- **PostgreSQL:** stores environments, flags, per-environment configs and rules,
  one-way SDK-key digests, revisions, and audit events. SQLAlchemy sessions
  provide transaction boundaries; Alembic owns schema evolution.
- **Streamlit dashboard:** a Python HTTP client of the control plane. It does
  not write the database or reimplement evaluation behavior.
- **Python SDK and checkout demo:** the demo is a separate FastAPI application
  using the installable SDK package. SDK evaluations operate on a local
  in-memory snapshot; requests are made for refresh, not for individual flag
  checks.

## Configuration path

An administrator authenticates to the control plane and updates an environment
flag. The control plane checks the optional expected environment version,
locks the environment row on PostgreSQL, updates the configuration, increments
the version, writes the full configuration snapshot as an immutable revision,
and writes an audit event in one transaction. Failure rolls back these changes
together.

An SDK fetches `GET /sdk/v1/config` using its environment SDK key. The server
hashes the presented token and matches only an active key; the selected key
determines the environment. The response includes that environment's active
flags, rollout salt, and version, but no administrator credential or SDK key.
An ETag combines environment identity and configuration version. A matching
`If-None-Match` receives 304.

The SDK validates the complete response, then atomically swaps one immutable-
by-convention Python dictionary reference while holding a short state lock. It
does network I/O outside that lock. An evaluation captures one snapshot
reference and uses only it, so it never observes half a refresh. The SDK keeps
the previous snapshot on refresh failure and evaluates caller defaults when no
snapshot exists or it exceeds the configured maximum stale age.

## Evaluation and rollout

The shared implementation lives in `featureflow_sdk.evaluator` and is used by
the SDK and simulator. When a flag is enabled, enabled rules are processed by
priority. Conditions in a rule are ANDed, missing ordinary attributes fail
closed, and a matching rule with a percentage uses stable bucketing. The first
matching rule decides the result; otherwise base percentage configuration or
the environment default applies. A disabled environment flag is the kill
switch and returns the off value before considering targeting.

For stable assignment, SHA-256 hashes
`environment_salt:flag_key:stickiness_value`. The first 64 digest bits are
reduced modulo 10,000. A percentage `P` enables a user when the bucket is below
`P * 100`; therefore a fixed salt and identity preserve cohorts as percentage
thresholds rise. Changing the environment salt or flag key intentionally
creates a different assignment space.

## Version history and consistency

An environment has a monotonically increasing configuration version. A
revision stores the serialized state at a version, and audit events record the
operation and prior/current states. Rollback copies the selected snapshot into
the live configuration and writes another revision at the next version; it
does not reuse or delete the old version. `expected_version` provides
optimistic concurrency detection; stale writes return HTTP 409. PostgreSQL row
locking serializes concurrent writers when they use the same environment.

## Delivery semantics and limitations

SDK delivery is polling, not push. Expected propagation is bounded by the
configured poll interval only while a client can reach the API. A disconnected
client keeps its cached state until maximum staleness expires, then returns
caller defaults. The product does not claim connected-client presence because
the SDK does not report heartbeats. See [SECURITY.md](SECURITY.md) and
[docs/limitations.md](docs/limitations.md) for security and product constraints.
