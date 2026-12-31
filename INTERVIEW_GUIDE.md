# FeatureFlow interview and learning guide

This guide is intended to help a developer explain the project honestly, from
product purpose to implementation choices. It is not a claim that the first
release has every enterprise feature. The control plane, local Python SDK,
deterministic evaluator, version history, dashboard, and demo are implemented;
limitations are listed at the end.

## A. Product knowledge

A **feature flag** is a named runtime decision that selects an application
behavior without requiring a new application deployment. **Controlled
release** is the practice of choosing which users or environments receive a
deployed capability. A **gradual rollout** expands that cohort in measured
steps. A **kill switch** rapidly returns a feature to its off behavior.

Deployment changes code running in an environment; release changes the
audience allowed to use a code path. FeatureFlow makes the latter a
configuration operation. It targets server-side applications needing
environment separation, deterministic user assignment, a quick off switch,
auditable changes, and rollback.

## B. Architecture and data flow

1. An administrator uses Streamlit, which sends authenticated HTTP requests to
   FastAPI.
2. FastAPI validates requests with Pydantic, applies business rules, and uses
   SQLAlchemy transactions to persist environment/flag configuration.
3. Configuration writes increment the environment version and save a snapshot
   revision and audit event in the same transaction.
4. An SDK fetches `/sdk/v1/config` using its environment SDK key. The server
   authenticates the key digest and serializes only that environment's active
   flag state.
5. The SDK keeps the response locally, polling with ETag/If-None-Match.
6. On each application decision, the SDK calls the shared Python evaluator.
   The example checkout app uses that SDK rather than reimplementing rules.

### Why these choices?

- **FastAPI:** type-driven validation, generated OpenAPI docs, sync database
  support, and a compact API surface.
- **PostgreSQL:** relational constraints and transactions fit environments,
  flags, revisions, and audit metadata; JSON fields hold validated conditions
  and snapshots without requiring a separate document store.
- **Streamlit:** a Python-only internal dashboard gets to working product
  controls without maintaining a separate JavaScript app.
- **A separate SDK:** product applications should consume a reusable client
  rather than call control-plane internals or carry an admin credential.
- **Local evaluation:** no network latency on every flag check, fewer runtime
  dependencies on the control plane, and consistent decisions from a snapshot.
- **Polling:** easy to operate locally and easy to recover after disconnect;
  it trades instant push for a bounded poll delay and an honest stale-cache
  policy.

## C. Algorithms and semantics

### Stable assignment

FeatureFlow uses:

```text
digest = SHA256(UTF8(environment_salt + ":" + flag_key + ":" + identity))
bucket = integer(first 8 digest bytes) % 10,000
on when bucket < rollout_percentage * 100
```

At 10%, the threshold is 1,000, so buckets 0 through 999 qualify. At 25% the
threshold is 2,500. Since the same user gets one bucket, the original 10%
cohort is included in 25%, as long as salt, flag key, and identity are
unchanged. A user without a stable identity is safely excluded from a rule
requiring rollout rather than randomly assigned.

SHA-256 is selected for deterministic standard behavior, not password storage.
Python's `hash()` is intentionally not used because hash randomization can
change values between processes. The evaluator does not call `random`.

### Conditions and priority

Rules are ordered by ascending priority. All conditions in one rule must match
(AND); the first matching rule decides. Supported comparisons are equality,
inequality, membership, containment, numeric/string ordering, and existence.
Missing or incompatible values fail closed. No arbitrary expressions or Python
`eval()` are supported. If no enabled rule matches, base rollout/default
configuration decides.

### Versioning, ETag, and rollback

Each environment has an integer configuration version. Writes check optional
`expected_version` and reject stale edits with 409. Successful updates
transactionally advance the version and store immutable snapshot/audit
records. The SDK sends an ETag with later fetches; unchanged config receives
HTTP 304 with no config body. Rollback copies an old snapshot into live state
and creates a newer revision; version numbers never go backwards.

## D. Backend concepts in this project

- **REST:** resource-oriented HTTP routes distinguish reads, creates, patches,
  deletes, and SDK config retrieval.
- **Pydantic:** validates API fields/operators, bounds condition/rule counts,
  and rejects unknown request attributes.
- **SQLAlchemy 2:** models and sessions map persistence with typed Python
  declarations and relationship constraints.
- **PostgreSQL transactions:** keep active config, version, revision, and audit
  consistent. A failed operation should not commit only part of that set.
- **Database constraints:** uniqueness prevents duplicate environment names,
  flag keys, environment/flag configs, and revision numbers.
- **Alembic:** versioned schema migrations make deployment evolution explicit;
  the API does not depend on `create_all()` in production.
- **Optimistic concurrency:** clients may send the version they edited.
  Mismatch is a visible 409 rather than lost update.
- **Authentication:** management calls use a distinct administrator key;
  SDK keys are environment-specific and stored by digest.
- **ETag/304:** validators let clients check for newer state while avoiding
  downloading unchanged snapshots.
- **Thread safety:** the SDK uses a short lock to capture or swap the snapshot;
  network fetches run outside the lock.

## E. SDK behavior and failure model

An SDK is a reusable client library that hides protocol and evaluation details.
`featureflow-sdk` can be installed from the repository's `featureflow_sdk/`
directory or used as part of the project install. `FeatureFlowClient.start()`
fetches initial configuration and starts optional polling. `close()` stops the
worker and owned HTTPX client; the context manager guarantees cleanup.

`is_enabled`, `get_value`, and `get_flag_details` evaluate against cached
configuration with no request per call. Configuration responses are validated
before an atomic reference swap. An unsuccessful refresh reports the last error
and preserves the prior snapshot. HTTP 304 counts as a successful contact.
No cache or a cache older than `max_stale_seconds` returns the caller's
fallback/default. Bad SDK credentials do not expose admin access and are
reported in status. Multiple application threads can evaluate concurrently
against the same stable snapshot.

## F. Interview questions and answers

### Basic (30)

1. **What is a feature flag?** A named runtime configuration that chooses a
   behavior path without a new application deployment.
2. **Why do teams use flags?** To decouple deploy from release, target
   audiences, test behavior, and quickly disable a risky feature.
3. **What is a gradual rollout?** Enabling a feature for a controlled,
   progressively larger subset of users.
4. **What is a kill switch?** A high-priority off control that disables a
   feature quickly through configuration.
5. **How is deployment different from release?** Deployment puts code in an
   environment; release allows a selected audience to use that code.
6. **What does FeatureFlow solve?** It provides centralized, per-environment
   feature configuration and a reusable local-evaluation SDK.
7. **What are its main services?** FastAPI control plane, PostgreSQL, Streamlit
   dashboard, SDK, and example checkout app.
8. **Why is the SDK Python?** The product specifically targets Python services
   and keeps evaluation local with a small installable package.
9. **Why does the SDK cache config?** Network calls per evaluation add latency
   and make every request depend on control-plane availability.
10. **Where does a flag's config live?** In an environment-specific
    environment-flag configuration record.
11. **Can production and staging differ?** Yes; each environment has its own
    enabled state, value, rules, rollout percentage, and salt.
12. **What types are supported?** BOOLEAN and JSON configuration flags.
13. **What is a targeting context?** Caller-provided attributes such as
    `user_id`, `plan`, or `country` used by declarative conditions.
14. **What does AND mean for conditions?** Every condition on a rule must match.
15. **How are rules ordered?** Ascending numeric priority; first matching
    enabled rule determines the result.
16. **What happens when an attribute is missing?** Ordinary comparisons fail
    closed; `NOT_EXISTS` can explicitly target the absence.
17. **Which hash algorithm is used for rollout?** SHA-256 with stable inputs.
18. **Why not Python `hash()`?** Its output may vary across interpreter
    processes due to hash randomization.
19. **What is the rollout bucket range?** An integer from 0 to 9,999.
20. **What threshold corresponds to 10%?** Buckets below 1,000.
21. **What is stickiness?** The identity attribute used to keep a user in the
    same assignment bucket across requests.
22. **What happens with no user ID?** Rollout requiring identity returns its
    safe off value rather than assigning randomly.
23. **What database is used?** PostgreSQL for intended deployment; isolated
    tests can use SQLite.
24. **What is an ETag?** A validator representing a particular environment
    configuration version.
25. **What is HTTP 304?** “Not modified”; the client can reuse its cached body.
26. **What credentials does the admin API use?** A separate configured
    `X-Admin-API-Key`.
27. **Are SDK keys stored as plaintext?** No, only a SHA-256 digest is stored.
28. **Does a browser receive the SDK key?** It must not; these are server-side
    Python SDK credentials.
29. **What is an audit event?** A record of a control-plane action, actor
    label, timestamp, and before/after state.
30. **What is an environment revision?** An immutable snapshot of an
    environment configuration at one version.

### Intermediate (30)

31. **Walk through a flag evaluation.** The SDK captures a local snapshot,
    checks global enabled state, evaluates enabled ordered rules, applies a
    stable rollout if required, and returns a configured value or caller
    default.
32. **How is the rollout cohort stable?** Identical salt, flag key, and
    stickiness value generate the same SHA-256 bucket each time.
33. **Why does 10% nest inside 25%?** Both are prefixes of one bucket space;
    a lower threshold is a subset of a higher threshold.
34. **What changes the cohort?** Changing identity, salt, flag key, or hash
    algorithm changes the bucketing input or mapping.
35. **How do conditions avoid unsafe execution?** They are validated JSON
    fields evaluated by a fixed operator dispatch; no expression parser/eval.
36. **Why reject incompatible types?** To avoid surprising coercion causing a
    rule to match unexpectedly.
37. **What happens if the flag is globally disabled?** Evaluation stops before
    targeting and returns its off value.
38. **How are JSON flags evaluated?** The matching rule may provide a JSON
    `result_value`; otherwise the environment default is returned.
39. **What are rule limits?** Up to 100 rules and 20 conditions per rule in
    this initial release.
40. **How does the SDK refresh?** A worker periodically requests config with
    bearer authentication and sends the previous ETag.
41. **What happens on HTTP 304?** It keeps the snapshot and advances the
    last-successful-contact time.
42. **What happens on a network error?** It retains the last valid snapshot,
    surfaces the error, and keeps using it until it becomes stale.
43. **What happens after max stale age?** Evaluation returns caller defaults
    instead of indefinitely trusting old configuration.
44. **Why keep network I/O outside the state lock?** A slow endpoint should not
    block every application thread trying to evaluate a flag.
45. **How is snapshot application atomic?** A validated object is assigned
    under a short lock; each evaluation reads one object reference.
46. **How do writers avoid lost updates?** They submit `expected_version`;
    the API checks it and returns 409 on a stale value.
47. **What does PostgreSQL row locking contribute?** Concurrent writes to the
    same environment serialize while the transaction is applied.
48. **What must be in the same transaction?** Active config change, version
    increment, revision snapshot, and audit record.
49. **How does rollback work?** It loads the old snapshot, reconciles current
    config to it, increments the version, and adds a new revision/audit event.
50. **Why not restore the old version number?** Version numbers are
    synchronization tokens; moving backwards can make clients miss changes.
51. **How does key rotation work?** It revokes the prior key and returns a new
    random SDK secret once; only its digest is persisted.
52. **What prevents cross-environment SDK access?** The key record identifies
    one environment and the response uses only that environment's snapshot.
53. **Why use a separate SDK key and admin key?** SDK clients need read-only
    config delivery; admin credentials can mutate the control plane.
54. **What is returned by `/sdk/v1/config`?** Environment name, version,
    rollout salt, and active feature configs/rules.
55. **How are private fields excluded?** SDK config serialization explicitly
    selects only evaluation fields rather than returning ORM objects.
56. **How does Streamlit avoid duplicating business logic?** It invokes
    backend APIs for persistence, validation, and evaluation.
57. **How does the simulator stay consistent?** It calls the same shared
    evaluator as the SDK.
58. **What does cloning an environment do?** Copies its config/rules into a
    new environment with its own salt; the configurations then evolve
    independently.
59. **How does the demo prove decoupled release?** It uses a fixed SDK
    integration while changing the environment configuration through the
    dashboard.
60. **What happens if an SDK response is malformed?** The SDK rejects it,
    keeps the last good snapshot, and exposes the error in status.

### Advanced (20)

61. **What consistency model is provided?** Per-environment transactional
    writes with optional optimistic version checks and PostgreSQL row locking;
    SDK consumers observe updates eventually through polling.
62. **Is propagation instantaneous?** No. It is next successful poll, bounded
    by the polling interval only when connected.
63. **What state can an offline client use?** Its prior snapshot until
    configured max age, then it falls back to caller defaults.
64. **Why is stale-on-outage a trade-off?** Availability preserves a last
    known config; strict expiration prevents indefinite use of potentially
    dangerous stale decisions.
65. **What are ETag race implications?** ETag is tied to environment and
    version; a successful update increments version, so the next request
    cannot match the old validator.
66. **What happens if two writers read the same version?** First successful
    transaction advances it; a second with the old expected version gets 409.
    If no expected version is submitted, row locking serializes writes but
    last-writer intent still needs explicit concurrency policy.
67. **Why snapshot history instead of mutable-only state?** It makes changes
    inspectable and rollback reproducible, at the cost of storage and
    serialization work per update.
68. **What is a possible race in local SQLite tests?** SQLite does not provide
    PostgreSQL's row-level `FOR UPDATE`; production concurrency behavior must
    be verified against PostgreSQL.
69. **How would you make rollout hashing portable to a second SDK language?**
    Publish exact UTF-8 input encoding, digest byte selection, integer
    endianness, modulo and threshold rules, then add shared golden vectors.
70. **What caveat exists in modulo bucketing?** Mapping 2^64 values into
    10,000 buckets has a tiny modulo bias; it is negligible for product rollout
    but can be eliminated with rejection sampling if required.
71. **Why first 64 digest bits?** A fixed-endian slice provides an
    implementation-independent integer while keeping calculation simple.
72. **How would you protect dashboard administration in production?** Replace
    shared API key authentication with an identity provider, sessions/SSO,
    role-based authorization, CSRF-aware browser flows, and actor attribution.
73. **How would you scale config reads?** Add conditional HTTP caching and
    multiple stateless API workers; profile before adding cache infrastructure.
    Current PostgreSQL and ETag delivery are the baseline.
74. **How would you implement push?** Add a managed streaming channel or
    server-sent events plus reconnection/version semantics; preserve polling
    fallback and stale behavior.
75. **How would you add real rollout metrics?** SDK event ingestion with
    privacy minimization, sampling, aggregation, retention and clear
    denominators; do not infer exposure from config fetches.
76. **Why is SHA-256 not a credential password hash?** It is fast and enables
    stable bucketing; human passwords need a deliberately slow salted KDF.
    SDK keys are high entropy, so a one-way digest supports lookup.
77. **What should be monitored?** API readiness/latency/errors, DB health,
    config update failures, SDK refresh version/error through explicit client
    telemetry, and stale evaluation counts if telemetry is added.
78. **How would you harden SDK config transport?** TLS, scoped key rotation,
    least-privilege endpoints, response validation, rate limiting, and careful
    handling of keys in process memory/logging.
79. **What would a large config do to SDK memory and refresh time?** Snapshot
    size and JSON parsing increase; measure payload size, use compression and
    selective config if needed, and keep atomic publication semantics.
80. **What would you test before multi-region deployment?** Cross-region
    database consistency, version ordering, retry/duplicate updates,
    deterministic golden vectors, key rotation propagation, stale policies,
    and failover behavior under network partitions.

## G. Code walkthrough

| File | Responsibility |
|---|---|
| `featureflow/main.py` | FastAPI routes, request schemas, auth dependencies, config transactions, SDK config, revisions, audit, simulator |
| `featureflow/database/models.py` | SQLAlchemy entities, keys, constraints, and relationships |
| `featureflow/database/session.py` | Engine, session factory, FastAPI DB dependency |
| `migrations/env.py` and `migrations/versions/` | Alembic configuration and schema baseline |
| `featureflow/core/config.py` | Environment-based settings |
| `featureflow_sdk/client.py` | HTTPX refresh, ETag, poll thread, atomic cache, status and public evaluation methods |
| `featureflow_sdk/evaluator.py` | Shared condition/rule evaluation and result details |
| `featureflow_sdk/hashing.py` | SHA-256 deterministic bucket function |
| `dashboard/api_client.py` | Authenticated dashboard HTTP wrapper |
| `dashboard/app.py` | Overview, flag/environment/config UI, simulator, revisions/audit, SDK settings, demo integration |
| `scripts/seed_demo.py` | Idempotent default environment and sample data seed |
| `examples/demo_app/main.py` | Checkout endpoints that consume the SDK |
| `tests/` | Pure evaluator, SDK transport/cache, API and PostgreSQL smoke checks |

### Main data flows

- **Configuration write:** validate request → lock/read environment → compare
  expected version → update config/rules → increment environment version →
  serialize snapshot → insert revision/audit → commit.
- **SDK refresh:** send bearer key and ETag → authenticate to one environment →
  return 200 snapshot or 304 → validate complete body → atomically replace
  snapshot → preserve previous one on failure.
- **Evaluation:** acquire current snapshot reference → resolve flag → apply
  kill switch/rules/stable rollout/default → return value and optional detail.
- **Rollback:** load immutable revision → reconcile environment config → write
  a new version/revision/audit record rather than modifying old history.

## H. Trade-offs

- **Local vs remote evaluation:** local checks are fast and resilient but may be
  stale; remote checks can be fresher but add latency and runtime dependency.
- **Polling vs push:** polling is simpler and recovers naturally but is not
  immediate. Push needs connection lifecycle, fan-out and reconnection logic.
- **SHA-256 vs specialized hash:** SHA-256 is standard and portable; a fast
  non-cryptographic hash could be cheaper but requires explicit cross-language
  compatibility guarantees.
- **Deterministic vs random assignment:** deterministic assignment preserves
  user experience and cohort nesting; random assignment would reshuffle users.
- **In-memory cache vs per-call HTTP:** memory snapshots make evaluation
  independent of network latency; they require refresh and stale policy.
- **Snapshots vs mutable state:** immutable versions aid audit/rollback but
  store repeated data. Deltas could reduce storage but complicate restoration.
- **Admin API key vs identity system:** a shared key is small and appropriate
  for local demo; it lacks user-level attribution, role controls, SSO, and
  session protections needed for production administration.

## I. Honest limitations and defense checklist

Implemented: core CRUD, environment-specific config, per-environment hashed
SDK keys and rotation/revocation, deterministic evaluation, rules, local cache
and polling, ETag, simulator, revisions/audit/rollback, kill switch, dashboard,
seeded example, migration, CI and documentation.

Not implemented: individual admin accounts/roles, reusable segments, evaluation
analytics/traffic charts, push delivery, rate limiting, browser SDK, complete
visual rule-builder, distributed load/race benchmarks, and managed cloud
deployment. The control plane currently uses a shared admin secret, and local
development values are not production credentials.

When presenting the project, explain the precise evaluation order, key
separation, atomic snapshot swap, conflict/version behavior, and offline stale
policy. Be clear that polling does not promise instant kill-switch propagation.
Do not claim evaluation counts or online client presence; neither is collected.
