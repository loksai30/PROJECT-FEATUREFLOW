# FeatureFlow Project Plan

## Architecture

FeatureFlow is a single-workspace control plane. A FastAPI application owns all
business rules and serves authenticated management APIs plus a separate
environment-key-authenticated SDK configuration API. PostgreSQL stores
environments, flags, environment configurations, targeting rules, key hashes,
immutable configuration revisions, and audit events. A Python SDK downloads
versioned snapshots conditionally, swaps them atomically, and evaluates flags
locally. A Streamlit dashboard is an HTTP client of the control plane. A small
FastAPI checkout demo exercises the SDK as a real application dependency.

The evaluation contract is shared between the service, SDK, and simulator:
disabled configuration; ordered enabled rules with ANDed conditions; optional
stable SHA-256 rollout; configured default. Buckets are integers in
`[0, 10000)` and a percentage `P` enables buckets below `P * 100`.
Environment salt, flag key, and configured stickiness value form the hash input.

## Feature Checklist

- [x] Python 3.12 project metadata, configuration, structured logging, and CI.
- [x] SQLAlchemy 2 models, PostgreSQL connection/session management, Alembic
      baseline migration, constraints, and seeded default environments.
- [x] Authenticated environment and flag CRUD, per-environment configurations,
      ordered safe targeting rules, and validation.
- [x] Stable shared evaluation and rollout simulator, including bulk results.
- [x] Hashed environment SDK keys, rotation/revocation, environment isolation,
      versioned SDK config endpoint, ETag/304 support.
- [x] Atomic config revisions, optimistic version checks, audit events, rollback,
      and kill switch updates.
- [x] Reusable local Python SDK with atomic thread-safe cache, conditional
      refresh, background polling, stale-cache limits, and status reporting.
- [x] Streamlit dashboard that reads and writes through backend APIs.
- [x] SDK-backed checkout demo and realistic seed data.
- [x] Docker deployment, local desktop runbook, README, architecture/evaluation/
      security/deployment docs, and comprehensive interview guide.
- [x] Unit, API, SDK, and database-backed integration coverage with honest
      execution results.

## Development Milestones

1. **Foundation:** package layout, settings, dependencies, persistence models,
   migration, health/readiness endpoints, and project plan.
2. **Control plane:** environment and flag CRUD, environment configuration,
   admin authentication, transactions, and seeded environments.
3. **Evaluation:** condition operators, rules, deterministic hashing, and
   shared API/SDK/simulator semantics.
4. **SDK delivery and client:** isolated SDK key auth, config serialization,
   ETag, snapshot client, polling, stale behavior, and concurrency guarantees.
5. **History and operations:** revisions, audit events, conflict detection,
   rollback, and kill switch.
6. **Product interfaces:** Streamlit management workflows, simulator, SDK
   settings, and SDK-backed example application.
7. **Verification and delivery:** repeatable tests, compose deployment, CI,
   security checks, operational docs, and interview materials.

Each milestone is kept runnable and its directly related checks are run before
building on it. If local infrastructure blocks a check, the limitation is
recorded rather than represented as a successful test.

## Testing Strategy

- Unit tests cover rule semantics, missing/incompatible context, hashing,
  rollout boundaries and cohort nesting, snapshot evaluation, and SDK failure
  handling.
- API tests cover validation, auth boundaries, CRUD, SDK isolation, ETags,
  history, rollback, and stale-version conflicts.
- PostgreSQL integration tests run migrations against a disposable PostgreSQL
  service and exercise transactional behavior.
- End-to-end smoke checks run the control plane and SDK-backed demo, change a
  configuration, refresh the SDK, and confirm the behavior changes without
  application source changes.
- Ruff and pytest are the baseline local checks; CI additionally provisions
  PostgreSQL and applies Alembic migrations.

## Security Checklist

- [x] Management API requires a separately configured admin credential and
      uses constant-time comparison.
- [x] SDK keys are generated with `secrets`, hashed at rest, scoped to one
      environment, rotatable, revocable, and never logged or returned again.
- [x] SDK configuration excludes admin credentials and private metadata.
- [x] Targeting conditions are validated data; no dynamic code evaluation.
- [x] Database writes use transactions and version checks; secrets are provided
      through environment variables and excluded from Git.
- [x] Documentation states server-side SDK key handling, context privacy
      considerations, polling/stale-cache limitations, and remaining gaps.

## Acceptance Criteria

The demonstrable release supports creating a flag, configuring it independently
per environment, targeting users, and progressively rolling out with stable
cohorts. An authenticated SDK fetches an environment-only versioned snapshot
and evaluates locally without a request per evaluation. Configuration updates
are auditable, revisioned, conflict-safe, and rollback creates a new revision.
The kill switch follows the same configuration update path. The dashboard and
example app exercise the real APIs and SDK; tests and startup instructions are
reproducible, and the final handoff distinguishes verified behavior from any
remaining limitation.
