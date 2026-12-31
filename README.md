# FeatureFlow

**Release features progressively. Control every user experience.**

FeatureFlow separates deploying application code from releasing it. Teams
configure a feature centrally, target selected users, ramp a rollout, and turn
it off without rebuilding the consuming application.

## What is included

- FastAPI management control plane with PostgreSQL persistence and Alembic
  migrations.
- Development, Staging, Production, additional environments, and isolated
  environment configuration.
- BOOLEAN and JSON feature flags, declarative targeting, percentage rollout,
  flag archival, and per-environment kill switches.
- Environment-scoped SDK keys (one-way hashes at rest), SDK config endpoint,
  ETag/304 responses, immutable revisions, audit records, and rollback.
- Standalone `featureflow-sdk` Python distribution with deterministic local
  evaluation, conditional HTTPX refresh, background polling, thread-safe
  snapshot replacement, stale limits, and status reporting.
- Streamlit dashboard, deterministic rollout simulator, and a working FastAPI
  checkout demo using the actual SDK.
- Docker Compose, GitHub Actions, tests, and an interview-oriented engineering
  guide.

## Architecture

The dashboard calls the FastAPI control plane; it does not access the database
directly. The control plane validates writes and stores the environment/flag
configuration, rules, key digests, revision snapshots, and audit records in
PostgreSQL. An SDK key selects exactly one environment. The SDK downloads that
environment's public-to-the-SDK configuration periodically and evaluates from
an in-memory snapshot; normal flag checks make no network calls. The demo app
uses the SDK just like another server-side Python service.

```text
Streamlit dashboard ──admin API key──> FastAPI control plane ──> PostgreSQL
                                             ▲                       │
                                             │ config + ETag         │
Checkout demo ── FeatureFlow Python SDK ─────┘                       │
                  local rule evaluation <────────────────────────────┘
```

See [ARCHITECTURE.md](ARCHITECTURE.md), [EVALUATION_ENGINE.md](EVALUATION_ENGINE.md),
[SDK_GUIDE.md](SDK_GUIDE.md), [SECURITY.md](SECURITY.md), and
[docs/limitations.md](docs/limitations.md).

## Technology and layout

- Python 3.12; FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, Psycopg 3, HTTPX.
- Streamlit dashboard; PostgreSQL; pytest/pytest-cov/Ruff; Docker Compose.

```text
featureflow/             API, settings, SQLAlchemy models, migrations support
featureflow_sdk/         standalone SDK, shared evaluator and rollout hashing
dashboard/               Streamlit pages and HTTP API client
examples/demo_app/        SDK-backed e-commerce checkout application
scripts/                  idempotent demo seed script
migrations/               Alembic environment and baseline migration
tests/                    evaluator, SDK, API, and PostgreSQL smoke tests
docs/                     API, schema, deployment, and limitations references
process                   desktop-local deployment walkthrough
INTERVIEW_GUIDE.md        learning guide and 80 answered interview questions
```

## Start locally with Docker Compose

Install Git and Docker Desktop (or Docker Engine with Compose v2). In the
repository root:

```shell
cp .env.example .env
# Set ADMIN_API_KEY to a long private random value; keep the local demo values
# out of Git. POSTGRES_PASSWORD can also be changed before the first start.
docker compose up --build -d
docker compose ps
```

The first startup builds the Python image, waits for PostgreSQL, applies
Alembic migrations, seeds three environments and sample flags, then starts the
API, dashboard, and demo. The local Compose demo SDK key is stored in a
restrictive named volume, not in the repository.

- Dashboard: <http://localhost:8501>
- OpenAPI/Swagger: <http://localhost:8000/docs>
- API readiness: <http://localhost:8000/ready>
- Demo checkout: <http://localhost:8010/demo/checkout>
- Demo flags/config/health: `/demo/features`, `/demo/configuration`,
  `/demo/health` on port 8010.

Stop while retaining local data with `docker compose down`; remove the local
database and generated demo key only when intentionally resetting with
`docker compose down -v`. Logs: `docker compose logs -f api` (or `dashboard`,
`demo`, `db`).

Full desktop steps and troubleshooting are in the plain-text
[`process`](process) runbook.

## Run from Python

Python 3.12 and PostgreSQL 16+ are expected. From the repository root:

```shell
python3.12 -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e '.[dev]'
cp .env.example .env
# Set DATABASE_URL and ADMIN_API_KEY in .env.
alembic upgrade head
python -m scripts.seed_demo
uvicorn featureflow.main:app --reload --port 8000
```

Start the dashboard in another activated terminal with
`streamlit run dashboard/app.py`. The seed command writes the raw one-time local
development key to `.demo-sdk-key`; start the checkout example with
`DEMO_SDK_KEY_FILE=.demo-sdk-key uvicorn examples.demo_app.main:app --reload --port 8010`
on Linux/macOS. On Windows PowerShell, set
`$env:DEMO_SDK_KEY_FILE = ".demo-sdk-key"` and then run
`uvicorn examples.demo_app.main:app --reload --port 8010`.

The reusable SDK can also be installed alone:

```shell
pip install ./featureflow_sdk
```

## Configure and evaluate a flag

1. Select an environment in the dashboard and create a flag, for example
   `new_checkout` with BOOLEAN type.
2. Select the Configuration page, choose the environment and flag, set its
   enabled state, value, rollout percentage, and optional targeting rules.
   The environment's configuration version is sent as `expected_version`;
   stale dashboard writes are rejected with HTTP 409 instead of silently
   overwriting newer configuration.
3. Use a rule shape such as:

   ```json
   {
     "name": "Premium users in India",
     "priority": 0,
     "enabled": true,
     "conditions": [
       {"attribute": "plan", "operator": "EQUALS", "value": "premium"},
       {"attribute": "country", "operator": "EQUALS", "value": "IN"}
     ],
     "result_value": true
   }
   ```

4. Preview a user or bulk cohort in Rollout Simulator. It uses the SDK's shared
   evaluator and does not change saved configuration.
5. In a server application:

   ```python
   from featureflow_sdk import FeatureFlowClient

   with FeatureFlowClient(
       sdk_key="server-side-environment-sdk-key",
       base_url="http://localhost:8000",
       refresh_interval_seconds=5,
       max_stale_seconds=300,
   ) as client:
       if client.is_enabled("new_checkout", {"user_id": "user-123", "plan": "premium"}):
           print("new checkout")
   ```

SDK keys are environment-specific server credentials; do not put them in
browser code. The key is displayed only in the create/rotate response. See the
[SDK guide](SDK_GUIDE.md) for JSON flag usage, status, manual refresh, and
failure semantics.

## Stable rollout behavior

FeatureFlow hashes `environment salt:flag key:stickiness value` with SHA-256,
uses the first 64 digest bits modulo 10,000, and compares the bucket with
`percentage * 100`. Thus 10% means buckets 0–999; increasing a rollout from
10% to 25% preserves the original 10% cohort for unchanged identity, salt, and
flag key. `user_id` is the default stickiness attribute. Missing identity is
handled safely (off), not assigned randomly. See [evaluation details](EVALUATION_ENGINE.md).

## Configuration propagation, kill switch, and rollback

Saving a configuration atomically increments the environment version and adds
an immutable snapshot revision and audit event. The SDK uses ETag conditional
polling; it does not receive instant push updates. A reachable SDK applies the
change on its next successful poll. A disconnected SDK may use its cached
snapshot until `SDK_MAX_STALE_SECONDS` expires, after which caller defaults are
returned. Status and last refresh are available from `get_client_status()`.

The Configuration page's enabled toggle is the environment kill switch. To
restore history, choose a revision in History & audit and roll it back. Rollback
creates a new version and audit event; it never lowers the version counter.

## Environment variables

`.env.example` lists local defaults.

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | SQLAlchemy URL; Compose sets its internal PostgreSQL URL |
| `ADMIN_API_KEY` | Management API credential; use a long random value |
| `DASHBOARD_API_KEY` | Dashboard management credential (Compose follows admin key) |
| `POSTGRES_PASSWORD` | Local Compose database password |
| `API_URL` | Control plane URL for SDK/demo/dashboard clients |
| `DEMO_API_URL` | Dashboard-to-demo URL |
| `DEMO_SDK_KEY` / `DEMO_SDK_KEY_FILE` | Server-side demo SDK credential |
| `SDK_REFRESH_INTERVAL_SECONDS` | Demo SDK poll period |
| `SDK_MAX_STALE_SECONDS` | Max age for SDK cached configuration |
| `LOG_LEVEL` | Python logging level |

Never commit `.env` or raw SDK keys. Local Compose values are for demonstration,
not public deployment.

## API reference

Management endpoints require `X-Admin-API-Key`; SDK endpoints require
`Authorization: Bearer <environment-sdk-key>`.

- `GET /health`, `GET /ready`
- Environment CRUD and clone: `/api/environments`
- Flag CRUD/archive: `/api/flags`
- Per-environment flag configuration: `/api/environments/{id}/flags`
- Rule operations: `/api/flags/{id}/rules`, `/api/rules/{id}`,
  `/api/rules/reorder`
- SDK key lifecycle: `/api/environments/{id}/sdk-keys`, `/api/sdk-keys/{id}/...`
- Revision history/rollback: `/api/environments/{id}/revisions`,
  `/api/revisions/{id}/rollback`
- Audit and simulator: `/api/audit`, `/api/simulator/evaluate`,
  `/api/simulator/bulk-evaluate`
- SDK config/health: `/sdk/v1/config`, `/sdk/v1/health`

See `/docs` interactively and [docs/api_guide.md](docs/api_guide.md) for route
details and status semantics.

## Database, migrations, and seed

Production schema changes are managed by Alembic, not application
`create_all()`. Run `alembic upgrade head` before API startup. The Compose API
service runs it before launching. `python -m scripts.seed_demo` is idempotent
and seeds defaults; on first use it generates one development SDK key and
writes its raw value to `.demo-sdk-key` (override with `DEMO_SDK_KEY_FILE`).

## Tests and lint

```shell
ruff check .
ruff format --check .
pytest --cov=featureflow --cov=featureflow_sdk --cov-report=term-missing
```

The fast API suite uses isolated SQLite. Set `DATABASE_URL` to PostgreSQL and
run `alembic upgrade head` to additionally run the PostgreSQL smoke test. A
disposable Docker test stack is available using
`docker compose -p featureflow-test -f docker-compose.test.yml up --build --abort-on-container-exit`,
then `docker compose -p featureflow-test -f docker-compose.test.yml down -v`.
CI provisions PostgreSQL, applies the migration, checks Ruff, and runs tests.

## Troubleshooting

- **Compose command missing:** install/update Docker Desktop or install the
  Docker Compose v2 plugin; the legacy `docker-compose` binary is not used.
- **API stays unhealthy:** check `docker compose logs api db`; verify database
  health and `.env` values. API startup applies migrations before serving.
- **Dashboard reports 401:** `DASHBOARD_API_KEY` must match the API's
  `ADMIN_API_KEY`; recreate containers after changing `.env`.
- **Demo is online but returns defaults:** inspect `/demo/health` for SDK
  `last_error`, confirm development SDK key file exists in named volume, API
  URL resolves from the demo container, and key remains active.
- **SDK still has old value:** wait one refresh interval, call `refresh_now()`,
  inspect SDK status/config version, and confirm the demo key belongs to the
  intended environment. Polling is not push.
- **Stale SDK uses defaults:** restore API connectivity and refresh; verify
  `SDK_MAX_STALE_SECONDS` is greater than the expected outage duration.
- **Local Python PEP 668 error:** use the project virtual environment commands
  above; do not install dependencies into system Python.

## Security and known limitations

SDK keys are hashed at rest and isolated by environment. Administrative and SDK
credentials are distinct. Targeting is validated data and never executable
code. Context is evaluated locally; callers should avoid sensitive attributes.
The first release does not provide user accounts/RBAC, reusable segments, push
delivery, evaluation telemetry, rate limiting, or full production identity
management. Additional constraints are listed in [SECURITY.md](SECURITY.md)
and [docs/limitations.md](docs/limitations.md).

## Roadmap

Potential follow-ups include a visual rule builder, role-based admin identity,
evaluation telemetry with real metrics, reusable segments, more sophisticated
SDK key management, streaming updates, PostgreSQL concurrency/load tests, and
managed deployment hardening. None of these are represented as shipped.

## Learning and project plan

[INTERVIEW_GUIDE.md](INTERVIEW_GUIDE.md) explains the product and implementation
and includes 80 answered basic/intermediate/advanced interview questions.
[PROJECT_PLAN.md](PROJECT_PLAN.md) records architecture, milestones, checks,
security items, and acceptance criteria.
