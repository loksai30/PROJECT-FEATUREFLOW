
# PROJECT: FEATUREFLOW
# Feature Flag Management & Controlled Release Platform

Act as a senior Python backend engineer, platform engineer, distributed systems engineer, SDK developer, database architect, QA engineer, and product engineer.

Your task is to BUILD a complete, functional, production-minded software product called FeatureFlow.

Do not merely generate a plan, architecture proposal, code snippets, or a basic prototype.

You must create the actual repository files, implement the application, execute it, test it, identify defects, fix them, repeat verification, and document the final system.

The result must be a project that a computer science student can understand, demonstrate, explain, and defend during SDE, backend engineering, and platform engineering interviews.

============================================================
1. PRODUCT VISION
============================================================

Product name: FeatureFlow

Tagline: Release features progressively. Control every user experience.

Problem:

Software companies frequently deploy new application features but do not want to expose them to every user immediately.

Deploying new code and releasing a feature should be separate operations.

Engineering teams need a way to:
- Enable features without redeploying applications.
- Disable problematic features quickly.
- Release features to specific users.
- Perform percentage-based rollouts.
- Separate development, staging, and production configuration.
- Target users using contextual attributes.
- Maintain configuration history.
- Roll back dangerous changes.
- Test rollout configurations before applying them.

Product:

FeatureFlow is a feature-flag management and controlled-release platform.

It provides:
1. A central management dashboard.
2. A FastAPI control plane.
3. A PostgreSQL metadata database.
4. A reusable Python SDK.
5. A deterministic local flag evaluation engine.
6. Environment-specific configuration.
7. Targeting and gradual rollout.
8. Configuration history and rollback.
9. A rollout simulation tool.
10. An example application demonstrating real integration.

The main value proposition:

An engineering team can deploy application code once and control which users receive each feature through FeatureFlow without redeploying that application.

Target users:
- Backend developers.
- Software engineering teams.
- Platform engineers.
- Product engineers.
- Release managers.

Build a focused, single-workspace product for the first version.

Do not spend time implementing complicated multi-tenant enterprise account management.

============================================================
2. NON-NEGOTIABLE REQUIREMENTS
============================================================

A. PYTHON-ONLY APPLICATION

All application code must be Python.

Use Python for:
- Backend.
- Dashboard.
- SDK.
- Rule engine.
- Rollout calculation.
- Database operations.
- Configuration management.
- Example application.
- Testing and scripts.

Do not create a React, Next.js, Angular, Vue, or Node.js frontend.

Streamlit may use its own internal frontend implementation, but do not introduce a separately maintained JavaScript application.

B. BUILD AN ACTUAL PRODUCT

The finished repository must contain:

- Working FastAPI backend.
- Working Streamlit dashboard.
- PostgreSQL persistence.
- Feature flag CRUD.
- Separate environments.
- Per-environment SDK keys.
- User targeting.
- Percentage rollout.
- Deterministic hashing.
- Local SDK evaluation.
- Background configuration polling.
- Thread-safe configuration caching.
- Kill switch.
- Configuration versioning.
- Audit history.
- Rollback.
- Rollout simulator.
- Working example application.
- API documentation.
- Automated tests.
- Docker deployment.
- Complete README.
- Complete INTERVIEW_GUIDE.md.

Do not create buttons that merely display success notifications.

Do not create charts using hardcoded or random values.

All important dashboard information must come from actual database records and application operations.

C. ENGINEERING SIMPLICITY

Keep the system modular and understandable.

Do not introduce:
- Kafka.
- Kubernetes.
- Redis.
- Celery.
- RabbitMQ.
- Microservices for every module.
- Neo4j.
- LangChain.
- LLM APIs.
- A separate JavaScript frontend.
- Unnecessary cloud infrastructure.

The initial release must work locally using Docker Compose.

D. REAL ENGINEERING PRACTICES

Use:
- Type hints.
- Pydantic validation.
- SQLAlchemy 2.x.
- Alembic migrations.
- Transactions.
- Database constraints.
- Structured logging.
- Error handling.
- Dependency management.
- Environment configuration.
- Secure API keys.
- Automated tests.
- Reproducible development.

============================================================
3. TECHNOLOGY STACK
============================================================

Use:

Language:
- Python 3.12.

Backend:
- FastAPI.
- Pydantic v2.
- SQLAlchemy 2.x.
- Alembic.
- Psycopg 3.
- HTTPX.

Dashboard:
- Streamlit.
- Plotly where visualizations are useful.

SDK:
- Python package named featureflow-sdk.
- HTTPX for configuration retrieval.
- Python threading for optional background polling.
- hashlib for deterministic hashing.
- threading locks for configuration safety.

Database:
- PostgreSQL.

Testing:
- Pytest.
- Pytest-cov.
- Ruff.

Infrastructure:
- Docker.
- Docker Compose.
- GitHub Actions.

Use compatible and reasonably current stable package versions. Pin dependencies appropriately.

Do not install unnecessary packages.

============================================================
4. SYSTEM ARCHITECTURE
============================================================

Build four major components.

A. CONTROL PLANE – FASTAPI

Responsible for:
- Managing feature flags.
- Managing environments.
- Managing targeting rules.
- Validating configurations.
- Managing SDK keys.
- Maintaining configuration versions.
- Recording audit events.
- Rollback.
- SDK configuration delivery.

B. MANAGEMENT DASHBOARD – STREAMLIT

Responsible for:
- Creating and managing feature flags.
- Configuring environments.
- Creating targeting rules.
- Configuring percentage rollouts.
- Viewing SDK keys.
- Viewing configuration history.
- Simulating user evaluations.
- Activating kill switches.
- Performing rollbacks.

The dashboard must interact with the backend using HTTP APIs.

Do not duplicate the backend's business logic in Streamlit.

C. PYTHON SDK

This is one of the most important components of FeatureFlow.

It must:
- Connect to the FeatureFlow SDK configuration endpoint.
- Retrieve environment-specific configuration.
- Maintain a local configuration cache.
- Evaluate feature flags locally.
- Support user targeting.
- Calculate percentage rollouts deterministically.
- Refresh configurations periodically.
- Support manual refresh.
- Handle server outages.
- Use sensible default values.
- Be safe for concurrent use by multiple application threads.

Feature evaluations must not require an HTTP request on every call.

D. POSTGRESQL DATABASE

Store:
- Environments.
- Feature flags.
- Environment-specific flag configurations.
- Targeting rules.
- Segments, if implemented.
- SDK key metadata.
- Configuration revisions.
- Audit events.

Use transactions for configuration updates and version creation.

============================================================
5. REPOSITORY INSPECTION FIRST
============================================================

Before development:

1. Inspect the complete repository.
2. Check the current Git branch.
3. Check git status.
4. Identify existing project files.
5. Inspect available Python versions.
6. Check Docker availability.
7. Inspect existing tests and configuration.
8. Identify reusable work.

Important:
- Do not assume the branch is named main.
- Do not assume an initial Git commit exists.
- Do not overwrite user files without inspection.
- Do not delete unrelated work.
- Do not force-push.
- Do not unnecessarily recreate an existing repository.

If the repository is empty, initialize the project correctly.

Create PROJECT_PLAN.md.

Include:
- Architecture.
- Feature checklist.
- Development milestones.
- Testing strategy.
- Security checklist.
- Acceptance criteria.

============================================================
6. ENVIRONMENT MANAGEMENT
============================================================

Implement three default environments:

1. Development.
2. Staging.
3. Production.

Each environment must have independent configuration.

A flag can have different settings in different environments.

Example:

Flag: new_checkout

Development:
- Enabled.
- 100% rollout.

Staging:
- Enabled.
- 50% rollout.

Production:
- Enabled.
- 10% rollout.

The same flag must have independent environment-specific rules and configuration.

For each environment implement:
- Environment name.
- Description.
- Unique identifier.
- SDK key.
- Configuration version.
- Stable rollout salt.
- Created timestamp.
- Updated timestamp.
- Active/inactive state.

Allow creating, editing, and deleting additional environments.

Protect the seeded/default environments from accidental destructive operations where appropriate.

Provide a safe environment configuration cloning operation.

Cloning must create an independent configuration copy, not an ongoing link between two environments.

============================================================
7. FEATURE FLAG MANAGEMENT
============================================================

Implement complete flag CRUD.

A feature flag must contain:

- Unique flag key.
- Display name.
- Description.
- Flag type.
- Owner or team label.
- Tags.
- Created timestamp.
- Updated timestamp.
- Archived status.

Support two initial flag types:

A. BOOLEAN FLAG

Example:

new_checkout = true or false

Applications can use:

client.is_enabled(
    "new_checkout",
    context={"user_id": "user_100"}
)

B. JSON CONFIGURATION FLAG

Example:

checkout_configuration = {
    "button_color": "blue",
    "show_discount": true,
    "max_items": 10
}

Applications can use:

client.get_value(
    "checkout_configuration",
    context={"user_id": "user_100"},
    default={}
)

The JSON configuration must be validated and safely serialized.

Each flag must have environment-specific configuration.

Allow:
- Creating a flag.
- Editing metadata.
- Archiving a flag.
- Viewing configurations.
- Enabling/disabling in an environment.
- Configuring targeting.
- Viewing revision history.

Enforce unique flag keys.

Validate flag names and keys.

Do not silently change the data type of an existing flag.

============================================================
8. TARGETING RULE ENGINE
============================================================

Build an extensible rule engine.

Users should be able to create custom targeting rules.

Example:

Enable new_checkout when:
- plan == "premium"
AND
- country == "IN"

Another example:

Enable new_dashboard when:
- user_id IN ["user_1", "user_2", "user_3"]

Implement these operators:

- EQUALS.
- NOT_EQUALS.
- IN.
- NOT_IN.
- CONTAINS.
- GREATER_THAN.
- GREATER_THAN_OR_EQUAL.
- LESS_THAN.
- LESS_THAN_OR_EQUAL.
- EXISTS.
- NOT_EXISTS.

Conditions within a rule use AND logic.

Rules are evaluated in priority order.

Define exact evaluation semantics:

1. If the flag is disabled globally in that environment, return the fallback/off result.
2. Apply any explicitly configured exact-user override if supported.
3. Evaluate enabled targeting rules in priority order.
4. A rule matches only when all its conditions match.
5. If the matching rule has a rollout percentage, evaluate deterministic user bucketing.
6. The first matching rule determines the result.
7. If no rule matches, return the environment's default value.

Make the evaluation behavior deterministic and consistent across API and SDK implementations.

For JSON configuration flags, a matching rule may return a configured JSON value.

Validate condition types against evaluation context values.

If an attribute is missing, do not accidentally treat the condition as matched.

Handle incompatible types safely.

Do not allow arbitrary Python expressions or executable code in targeting rules.

Do not use eval().

Limit the maximum number of conditions and rules per flag to reasonable configurable limits.

Optional advanced feature:
Implement reusable user segments after the core targeting engine is fully functional.

A segment is a named reusable group of conditions that can be referenced by multiple flags.

Do not delay the core system to implement advanced segment functionality.

============================================================
9. DETERMINISTIC PERCENTAGE ROLLOUT
============================================================

This is the primary standout feature.

Implement stable percentage-based feature rollouts.

Example:

A company wants to enable a new checkout experience for 10% of its users.

The platform must consistently place each user into a stable rollout bucket.

The same user should receive the same result across:
- Multiple API requests.
- Multiple SDK instances.
- Process restarts.
- Different application servers.
- Different days.

Do not use Python's built-in hash() function.

Python hash values can change between processes and are not suitable for deterministic cross-process bucketing.

Use hashlib SHA-256.

Define a documented stable bucketing algorithm.

For example:

bucket_input =
    environment_salt + ":" + flag_key + ":" + stickiness_value

digest = SHA256(bucket_input)

bucket = integer derived from the digest, normalized to a range from 0 to 9999.

A rollout percentage P is enabled when:

bucket < P * 100

Use a stable stickiness attribute.

Default:
- user_id.

Allow a custom stickiness attribute where configured.

If the required stickiness attribute is missing, return the documented safe fallback rather than randomly choosing a bucket.

Requirements:

- Percentage range validation: 0 to 100.
- Support integer and decimal percentages where practical.
- Stable results.
- No use of random numbers during evaluation.
- No dependence on process-specific hashing.
- Configurable rollout salt.
- Environment-specific rollout salt.

Test:
- Same user receives the same bucket repeatedly.
- Same user receives the same result across SDK instances.
- Same user receives the same bucket after application restart.
- 10% rollout is a subset of 25% rollout when the bucketing salt is unchanged.
- 25% rollout is a subset of 50%.
- Different flags can have independent bucketing.
- Different environments can have independent assignments.
- 0% and 100% behave correctly.
- Missing user identity is handled safely.

The UI should allow common rollout percentages:
- 1%.
- 5%.
- 10%.
- 25%.
- 50%.
- 75%.
- 90%.
- 100%.

Also permit a custom percentage.

Display the chosen rollout percentage and explain how stable assignment works.

============================================================
10. PYTHON SDK – CORE DELIVERABLE
============================================================

Create a reusable Python package.

Package name:
featureflow-sdk

The package must be usable in another Python application.

Example usage:

from featureflow_sdk import FeatureFlowClient

client = FeatureFlowClient(
    sdk_key="environment-specific-sdk-key",
    base_url="http://localhost:8000",
    refresh_interval_seconds=5
)

client.start()

if client.is_enabled(
    "new_checkout",
    context={
        "user_id": "user_123",
        "plan": "premium",
        "country": "IN"
    },
    default=False
):
    print("New checkout enabled")
else:
    print("Old checkout enabled")

Example JSON configuration:

checkout = client.get_value(
    "checkout_configuration",
    context={"user_id": "user_123"},
    default={"button_color": "gray"}
)

Implement the following SDK methods:

1. start()
   Start the client and retrieve initial configuration.

2. close()
   Stop background polling and clean up resources.

3. refresh_now()
   Request configuration refresh immediately.

4. is_enabled(flag_key, context, default)
   Evaluate a boolean feature locally.

5. get_value(flag_key, context, default)
   Evaluate a JSON configuration flag locally.

6. get_flag_details(flag_key, context)
   Return evaluation details for debugging.

7. get_client_status()
   Return SDK health, last successful refresh, current config version, and cache status.

8. Context manager support.

Example:

with FeatureFlowClient(...) as client:
    enabled = client.is_enabled(...)

SDK behavior:

- Fetch configuration at startup.
- Keep an in-memory configuration snapshot.
- Poll according to the configured interval.
- Support ETag and conditional HTTP requests.
- Support HTTP 304 responses.
- Avoid unnecessary full configuration downloads.
- Keep the previous working configuration if a refresh fails.
- Use a configurable maximum stale duration.
- Use safe defaults if no configuration is available.
- Do not perform network calls during normal flag evaluation.
- Ensure configuration updates are applied atomically.
- Support concurrent application threads.

Thread-safety requirements:

Use appropriate synchronization.

An evaluation should use one consistent configuration snapshot.

A background configuration refresh must not expose partially updated configuration.

Avoid holding a global lock during lengthy network requests.

Make the SDK safe to use from typical multi-threaded Python web applications.

Handle:
- Connection errors.
- Timeouts.
- Invalid JSON.
- Authentication failure.
- Missing flags.
- Invalid context.
- Stale configuration.
- Server unavailable.
- Malformed configuration.

Document the behavior of each failure mode.

Do not silently turn every failure into a successful evaluation.

Return defaults where required and expose useful SDK status information.

The SDK must not contain the administrator API key.

============================================================
11. CONFIGURATION DELIVERY API
============================================================

Implement a separate SDK-facing API.

Recommended endpoint:

GET /sdk/v1/config

The endpoint must:

1. Authenticate the environment SDK key.
2. Identify the correct environment.
3. Return only that environment's active feature configuration.
4. Exclude administrator secrets.
5. Exclude unrelated private metadata.
6. Include a configuration version.
7. Include the environment's rollout salt.
8. Include flag rules and required evaluation configuration.
9. Support ETag.
10. Support If-None-Match.
11. Return HTTP 304 when configuration has not changed.

Example response concept:

{
    "environment": "production",
    "version": 42,
    "flags": {
        "new_checkout": {
            "type": "BOOLEAN",
            "enabled": true,
            "default_value": false,
            "rules": []
        }
    }
}

This is an example of the response concept, not a requirement to copy this exact internal schema.

Validate the final response contract.

Use versioning consistently.

Whenever an environment configuration changes, its configuration version must increase.

============================================================
12. SDK KEY MANAGEMENT AND SECURITY
============================================================

Implement environment-specific SDK keys.

Each environment should have its own SDK key.

Requirements:

- Generate unpredictable keys using Python's secrets module.
- Never reuse administrator keys as SDK keys.
- Store only a secure hash of SDK keys in the database.
- Display newly generated keys only when created or rotated.
- Support key rotation.
- Support revocation.
- Support environment association.
- Do not expose raw SDK keys in normal API responses.
- Never write keys to logs.
- Do not include secrets in Git.
- Do not put administrative keys in the SDK.
- Use environment variables for administrative credentials.

The SDK endpoint must only expose the environment's public-to-that-SDK configuration, not administrative capabilities.

The dashboard should use a separately configured administrator API key.

Use constant-time credential comparison where applicable.

Document that these are server-side Python SDK keys. Do not expose them in public browser-side application code.

============================================================
13. CONFIGURATION VERSIONING AND AUDIT HISTORY
============================================================

Implement complete environment configuration versioning.

Whenever a feature configuration is modified:
- Record the previous state.
- Record the new state.
- Increase the configuration version.
- Store an immutable revision.
- Record an audit event.
- Update the timestamp.

Audit entries should include:
- Environment.
- Flag.
- Action.
- Previous configuration.
- New configuration.
- Actor label.
- Timestamp.
- Revision number.

Do not store SDK secrets in audit records.

Support:
- Viewing revision history.
- Comparing revisions.
- Inspecting changes.
- Viewing previous values.
- Rolling back.

Rollback behavior:

1. User selects a previous revision.
2. FeatureFlow loads the selected configuration.
3. The previous configuration becomes the active configuration.
4. A NEW revision is created.
5. Configuration version increases.
6. A rollback audit event is stored.
7. SDKs receive the updated configuration on their next refresh.

Never move version numbers backwards.

Rollback must be a new configuration change, not destructive replacement of history.

Use database transactions so the active configuration and version history remain consistent.

============================================================
14. RAPID KILL SWITCH
============================================================

Implement a prominent kill switch for each flag in each environment.

Example:

new_checkout is causing production failures.

An administrator should be able to disable it without deploying new application code.

When the kill switch is activated:

1. The environment flag configuration is updated.
2. The change is persisted.
3. A new configuration version is created.
4. An audit event is written.
5. The SDK fetch endpoint returns the updated configuration.
6. Connected SDKs apply the new configuration during their next successful refresh.

Provide a manual refresh method for the SDK.

Display the configured propagation interval in the dashboard.

Important technical honesty:

Polling is not instantaneous push delivery.

Do not claim immediate propagation across disconnected SDKs.

If an SDK is offline, its cached configuration may remain in use until the configured staleness limit is reached.

Provide a configurable maximum stale duration and document its effect.

The dashboard should explain:
- Time of last successful SDK refresh where known.
- Current configuration version.
- Time of the latest configuration update.
- Expected polling delay.

Do not fake client-connected status if SDKs do not report their status.

============================================================
15. ROLLOUT SIMULATOR
============================================================

Build a polished Rollout Simulator.

This should be a major differentiating dashboard feature.

Users should be able to simulate feature evaluations without changing live application settings.

Inputs:
- Feature flag.
- Environment.
- User ID.
- User attributes.
- Rollout percentage.
- Targeting rules.

Outputs:
- Enabled or disabled.
- Matched rule.
- Rule priority.
- Calculated bucket.
- Rollout threshold.
- Fallback reason where applicable.
- Evaluation explanation.

Provide a bulk simulation option.

Generate a deterministic list of sample user IDs and show:
- Total simulated users.
- Enabled users.
- Disabled users.
- Actual simulated percentage.
- Expected percentage.
- Difference from expected distribution.

Make the simulation use the exact same evaluation engine as the actual SDK.

Do not create one evaluation implementation for the simulator and another for the SDK.

The simulator must support scenarios such as:

Scenario A:
10% production rollout.

Scenario B:
25% production rollout.

Scenario C:
100% staging rollout.

Scenario D:
Only premium customers.

Scenario E:
Only users from India.

Scenario F:
Internal employees receive a feature while other users do not.

Scenario G:
Kill switch disables a previously enabled feature.

Scenario H:
Priority rules produce different outcomes.

Clearly show that simulations are previews and do not modify active configurations unless the user explicitly saves changes.

============================================================
16. EXAMPLE APPLICATION
============================================================

Create an actual sample application demonstrating SDK integration.

Use FastAPI for the demo application.

Build a fictional e-commerce checkout system.

Include endpoints such as:

GET /demo/checkout

GET /demo/features

GET /demo/configuration

GET /demo/health

The demo application must use the actual FeatureFlow Python SDK.

Example:

If new_checkout is enabled for a user:
    return new checkout response

Otherwise:
    return old checkout response

Allow test user contexts to be passed safely.

Provide sample feature flags:

1. new_checkout
2. new_search
3. dark_mode
4. free_shipping_banner
5. checkout_configuration

Seed realistic environment configurations:

Development:
- Most flags enabled.

Staging:
- Selected features enabled at higher percentages.

Production:
- New checkout initially at a small rollout percentage.
- Other flags in sensible states.

The demo application must demonstrate that changing a flag in FeatureFlow changes behavior without editing or redeploying the example application's code.

Provide exact run instructions.

============================================================
17. STREAMLIT MANAGEMENT DASHBOARD
============================================================

Build a polished product dashboard.

It should resemble an actual developer platform.

Use:
- Clear navigation.
- Consistent spacing.
- Professional typography.
- Intuitive controls.
- Useful tables.
- Contextual help.
- Confirmation prompts for destructive changes.
- Loading indicators.
- Error messages.
- Status labels.

Every important component must use real backend data.

PAGE 1: OVERVIEW

Display:
- Total feature flags.
- Active flags.
- Archived flags.
- Number of environments.
- Recent configuration changes.
- Recent rollouts.
- Recently modified flags.
- Recent audit events.

Charts:
- Flags by environment.
- Active versus archived flags.
- Rollout percentages.
- Configuration changes over time.

Do not invent evaluation traffic metrics unless they are actually collected.

PAGE 2: FEATURE FLAGS

Display all flags.

Actions:
- Create.
- Edit.
- Archive.
- Search.
- Filter by tags.
- Inspect details.
- Select an environment.

PAGE 3: ENVIRONMENTS

Display:
- Development.
- Staging.
- Production.
- Configuration versions.
- SDK key status.
- Flag configurations.

Actions:
- Create environment.
- Edit environment.
- Clone environment configuration.
- Rotate SDK key.
- Revoke SDK key.

PAGE 4: FLAG CONFIGURATION

Allow configuration of:
- Default state.
- Environment enabled/disabled state.
- Rollout percentage.
- Targeting rules.
- Stickiness attribute.
- Fallback value.
- JSON configuration values.

PAGE 5: TARGETING RULES

Provide:
- Rule builder.
- Condition selection.
- AND condition support.
- Rule priority management.
- Rule enable/disable controls.
- Clear evaluation explanation.

PAGE 6: ROLLOUT SIMULATOR

Implement all simulator features defined earlier.

PAGE 7: CONFIGURATION HISTORY

Display:
- Version number.
- Timestamp.
- Environment.
- Changed flag.
- Actor label.
- Description of change.

Allow viewing a previous configuration and performing a rollback.

PAGE 8: AUDIT LOG

Display:
- Action.
- Environment.
- Flag.
- Actor.
- Timestamp.
- Previous and new values.

Support filtering by date, flag, and environment.

PAGE 9: SDK SETTINGS

Display:
- SDK setup instructions.
- Environment SDK key.
- Key creation date.
- Rotation.
- Revocation.
- Last configuration version.
- Configuration endpoint.
- Polling configuration instructions.

Show raw SDK keys only during their creation/rotation flow.

PAGE 10: DEMO AND INTEGRATION

Display:
- Example application status if it can be checked.
- Example Python integration code.
- Test user controls.
- Current flag evaluation.
- Instructions for running the demo.

Do not display a false online status if the demo process is unavailable.

============================================================
18. REST API
============================================================

Implement well-structured FastAPI endpoints.

Health:
- GET /health
- GET /ready

Environments:
- GET /api/environments
- POST /api/environments
- GET /api/environments/{id}
- PATCH /api/environments/{id}
- DELETE /api/environments/{id}
- POST /api/environments/{id}/clone

Feature flags:
- GET /api/flags
- POST /api/flags
- GET /api/flags/{id}
- PATCH /api/flags/{id}
- DELETE /api/flags/{id}
- POST /api/flags/{id}/archive

Environment flag configurations:
- GET /api/environments/{id}/flags
- GET /api/environments/{id}/flags/{flag_id}
- PUT /api/environments/{id}/flags/{flag_id}

Targeting:
- GET /api/flags/{id}/rules
- POST /api/flags/{id}/rules
- PATCH /api/rules/{id}
- DELETE /api/rules/{id}
- POST /api/rules/reorder

SDK keys:
- GET /api/environments/{id}/sdk-keys
- POST /api/environments/{id}/sdk-keys
- POST /api/sdk-keys/{id}/rotate
- POST /api/sdk-keys/{id}/revoke

Configuration:
- GET /api/environments/{id}/revisions
- GET /api/revisions/{id}
- POST /api/revisions/{id}/rollback

Audit:
- GET /api/audit

Simulator:
- POST /api/simulator/evaluate
- POST /api/simulator/bulk-evaluate

SDK:
- GET /sdk/v1/config
- GET /sdk/v1/health

Adjust individual routes where needed to preserve a consistent REST design.

API requirements:
- Pydantic schemas.
- Proper status codes.
- Pagination.
- Input validation.
- Consistent error responses.
- Authentication.
- Authorization checks.
- Transactional writes.
- OpenAPI documentation.
- Rate limiting where appropriate.

Use a configurable API key for administrator API access.

SDK configuration requests must use the separate environment-specific SDK key.

============================================================
19. DATABASE DESIGN
============================================================

Implement SQLAlchemy models and Alembic migrations.

Consider these entities:

Environment:
- id.
- name.
- description.
- active status.
- config version.
- rollout salt.
- timestamps.

FeatureFlag:
- id.
- key.
- name.
- description.
- type.
- owner.
- tags.
- archived status.
- timestamps.

EnvironmentFlagConfig:
- id.
- environment ID.
- flag ID.
- enabled status.
- default value.
- rollout configuration.
- JSON configuration.
- timestamps.

TargetingRule:
- id.
- flag configuration ID.
- name.
- priority.
- enabled status.
- conditions JSON.
- rollout percentage.
- result value.
- created timestamp.

SDKKey:
- id.
- environment ID.
- name.
- hashed key.
- active status.
- created timestamp.
- revoked timestamp.

ConfigurationRevision:
- id.
- environment ID.
- version number.
- configuration snapshot.
- created timestamp.
- actor label.
- change description.

AuditEvent:
- id.
- environment ID.
- flag ID where relevant.
- action.
- previous state.
- new state.
- actor label.
- timestamp.

Add Segment models only if reusable segments are successfully implemented.

Use:
- Foreign keys.
- Unique constraints.
- Appropriate indexes.
- JSONB for validated flexible configuration where appropriate.
- Timestamp columns.
- Transactional writes.

Add indexes for:
- Environment ID.
- Flag ID.
- Flag key.
- Configuration version.
- Audit timestamp.
- Rule priority.
- SDK key lookup hashes.

Prevent duplicate feature keys and duplicate environment names where appropriate.

Do not rely on create_all() as the production schema migration strategy.

Use Alembic.

============================================================
20. CONFIGURATION CONSISTENCY
============================================================

Configuration correctness is critical.

Every environment configuration update must be atomic.

The following must remain consistent:
- Active configuration.
- Configuration version.
- Revision history.
- Audit record.

Use a transaction.

Avoid race conditions when multiple administrators update the same environment.

Use optimistic concurrency control or appropriate row locking.

Support an optional expected configuration version on update requests.

If the caller submits a stale version:
- Reject the update.
- Return a clear conflict response.
- Do not silently overwrite newer changes.

Configuration rollback must also respect version concurrency.

Document the consistency model.

============================================================
21. PROJECT STRUCTURE
============================================================

Use a clean modular structure similar to:

featureflow/
    app/
        main.py

        api/
            routes/
            dependencies/
            schemas/
            middleware/

        core/
            config.py
            security.py
            logging.py
            exceptions.py

        database/
            models/
            session.py
            migrations/

        services/
            environment_service.py
            flag_service.py
            rule_service.py
            config_service.py
            revision_service.py
            audit_service.py

        evaluator/
            engine.py
            conditions.py
            hashing.py
            results.py

        sdk/
            config_serializer.py

    featureflow_sdk/
        __init__.py
        client.py
        evaluator.py
        hashing.py
        cache.py
        exceptions.py
        models.py

    dashboard/
        app.py
        api_client.py
        pages/
        components/

    examples/
        demo_app/
            main.py
            requirements.txt

    scripts/
        seed_demo.py
        generate_sdk_key.py
        reset_demo.py

    tests/
        unit/
        integration/
        api/
        sdk/
        end_to_end/

    docs/
        architecture.md
        evaluation_engine.md
        sdk_guide.md
        database_schema.md
        api_guide.md
        security.md
        deployment.md
        limitations.md

    .github/
        workflows/

    Dockerfile
    docker-compose.yml
    docker-compose.test.yml
    pyproject.toml
    requirements.txt
    alembic.ini
    .env.example
    .gitignore
    README.md
    INTERVIEW_GUIDE.md
    PROJECT_PLAN.md
    CHANGELOG.md
    LICENSE

Change the structure when there is a clear architectural reason.

Do not create empty modules merely to match this example.

============================================================
22. TESTING REQUIREMENTS
============================================================

Automated testing is mandatory.

A. UNIT TESTS

Test:
- Feature flag evaluation.
- Boolean flag behavior.
- JSON configuration behavior.
- All targeting operators.
- Rule priorities.
- AND condition semantics.
- Missing attributes.
- Invalid contexts.
- Deterministic hashing.
- Rollout boundary calculations.
- 0% rollout.
- 100% rollout.
- Missing stickiness identity.
- Environment isolation.
- Default fallback.
- SDK cache replacement.
- Cache staleness.
- Configuration version comparison.
- ETag behavior.
- SDK key hashing.
- Key rotation.
- Audit event creation.
- Configuration rollback.

B. SDK TESTS

Test:
- Initial configuration fetch.
- Background polling.
- Manual refresh.
- HTTP 304 handling.
- Network failure.
- Authentication failure.
- Server timeout.
- Malformed configuration.
- Cached configuration fallback.
- Stale cache behavior.
- Concurrent evaluation.
- Thread-safe snapshot updates.
- Resource cleanup.
- No network requests during repeated normal evaluations.

C. INTEGRATION TESTS

Use actual PostgreSQL.

Test:
- Database migrations.
- Environment creation.
- Feature creation.
- Environment-specific configuration.
- Targeting rules.
- SDK key creation.
- SDK configuration requests.
- Configuration version updates.
- Revision history.
- Rollback.
- Concurrent configuration modifications.
- Audit event persistence.

D. API TESTS

Test:
- Valid requests.
- Invalid requests.
- Missing required attributes.
- Duplicate flags.
- Unauthorized access.
- Revoked SDK keys.
- Incorrect environment keys.
- Missing resources.
- Invalid configurations.
- Version conflicts.
- Correct status codes.

E. END-TO-END TESTS

Test the actual workflow.

1. Create a feature flag.
2. Configure development with 100%.
3. Configure staging with 50%.
4. Configure production with 10%.
5. Create environment SDK keys.
6. Start the demo application.
7. Connect the Python SDK.
8. Evaluate different user identities.
9. Confirm deterministic results.
10. Increase production rollout to 25%.
11. Refresh SDK configuration.
12. Verify the expanded rollout group.
13. Activate the kill switch.
14. Verify SDKs observe the disabled configuration.
15. Create another configuration update.
16. Roll back to an earlier revision.
17. Verify a new revision was created.
18. Verify audit history.
19. Confirm the demo application behavior changes without changing its source code.

F. SECURITY TESTS

Verify:
- Admin credentials never appear in SDK configuration.
- SDK keys are stored as hashes.
- Revoked keys stop working.
- SDK keys are scoped to their environment.
- Keys do not appear in logs.
- Targeting rules cannot execute code.
- Inputs are validated.
- Users cannot access management endpoints using an SDK key.
- Configuration responses contain no administrative secrets.

============================================================
23. THREE-ROUND VERIFICATION
============================================================

Perform three separate verification rounds.

ROUND 1: STATIC AND UNIT TESTS

Run:
- Ruff.
- Type checks if configured.
- Unit tests.
- SDK tests.
- Coverage report.

Fix defects.

Re-run failures and the complete relevant test suite.

ROUND 2: POSTGRESQL AND INTEGRATION TESTS

Start PostgreSQL.

Run migrations.

Run:
- Database integration tests.
- Backend API tests.
- Rule-engine integration tests.
- Revision tests.
- Rollback tests.
- SDK configuration tests.
- Key authentication tests.

Fix defects.

Run the full integration suite again.

ROUND 3: COMPLETE APPLICATION TEST

Start Docker Compose.

Start:
- PostgreSQL.
- FastAPI.
- Streamlit.
- Demo application.

Perform the actual end-to-end workflows.

Test the management dashboard.

Test SDK integration.

Run a 10% rollout simulation.

Run a 25% rollout simulation.

Verify that the cohort at 10% is contained in the cohort at 25% when the salt and flag configuration remain unchanged.

Change a flag in the dashboard.

Verify that the SDK retrieves the new version.

Verify that normal evaluations continue to use the local snapshot instead of making an HTTP request on every evaluation.

Activate the kill switch.

Verify propagation on a connected SDK according to the configured polling interval.

Stop the API temporarily.

Verify that the SDK behaves according to its documented cache and fallback rules.

Restore the API.

Verify configuration refresh resumes.

Perform a rollback.

Verify that the configuration version increases rather than moving backwards.

Fix all discovered defects.

Do not remove tests or weaken test expectations merely to make the test suite pass.

If a tool or environment restriction prevents a verification task, clearly report the exact limitation and complete all remaining possible checks.

Never fabricate a test result.

============================================================
24. DOCUMENTATION
============================================================

Documentation is a major part of this deliverable.

README.md must explain:

1. What FeatureFlow is.
2. The problem it solves.
3. Product capabilities.
4. Architecture.
5. Technology stack.
6. Repository structure.
7. Installation.
8. Docker setup.
9. Environment variables.
10. Database setup.
11. Migrations.
12. Starting the backend.
13. Starting the dashboard.
14. Starting the example application.
15. Installing the SDK.
16. Creating a feature flag.
17. Configuring environments.
18. Creating targeting rules.
19. Configuring percentage rollouts.
20. Using the SDK.
21. Configuration refresh behavior.
22. Activating the kill switch.
23. Configuration rollback.
24. Using the rollout simulator.
25. Running tests.
26. Troubleshooting.
27. Security.
28. Known limitations.
29. Future roadmap.

ARCHITECTURE.md must explain:

- Control plane.
- Dashboard.
- SDK.
- Metadata database.
- Configuration delivery.
- Local evaluation.
- Background polling.
- SDK cache.
- Rule engine.
- Deterministic hashing.
- Version history.
- Rollback.
- Audit records.
- Configuration consistency.

EVALUATION_ENGINE.md must explain:
- Rule priority.
- Condition evaluation.
- AND logic.
- Default behavior.
- Missing attributes.
- Rollout algorithm.
- Hashing.
- Stickiness.
- Configuration value evaluation.
- Edge cases.

SDK_GUIDE.md must explain:
- Installation.
- Client initialization.
- Starting and closing.
- Boolean evaluation.
- JSON configuration.
- User context.
- Polling.
- Cache behavior.
- Error handling.
- Thread safety.
- Example integration.

SECURITY.md must explain:
- Admin authentication.
- SDK authentication.
- Key hashing.
- Key rotation.
- Environment isolation.
- Context privacy.
- Secret management.
- Known security limitations.

INTERVIEW_GUIDE.md is especially important.

Write it as a comprehensive learning document for the developer who must personally explain and defend the project.

Include:

A. PRODUCT KNOWLEDGE

- What is a feature flag?
- Why do organizations use feature flags?
- What is controlled release?
- What is gradual rollout?
- What is a kill switch?
- What is the difference between deployment and release?
- What problem does FeatureFlow solve?

B. ARCHITECTURE

Explain every component.

Explain:
- Why FastAPI is used.
- Why PostgreSQL is used.
- Why Streamlit is used.
- Why a separate SDK is required.
- Why local evaluation is useful.
- How configuration reaches an application.
- How configuration is cached.
- How versioning works.
- How rollback works.

C. ALGORITHMS

Explain:
- SHA-256.
- Deterministic hashing.
- Hash bucketing.
- Percentage-based allocation.
- Stickiness.
- Condition evaluation.
- Rule priority.
- Environment-specific configuration.
- ETag and conditional requests.

Include formulas and numerical examples.

For example, explain how a 10% rollout corresponds to buckets 0 through 999 out of 10,000.

D. BACKEND CONCEPTS

Explain:
- REST APIs.
- FastAPI.
- SQLAlchemy.
- Pydantic.
- PostgreSQL.
- Transactions.
- Database constraints.
- Alembic.
- Optimistic concurrency.
- HTTP authentication.
- Caching.
- ETag.
- HTTP 304.
- Background threads.
- Thread safety.

E. SDK ENGINEERING

Explain:
- What an SDK is.
- How the SDK is installed.
- How it fetches configuration.
- How local evaluation works.
- How to avoid a network call on every feature check.
- How caching works.
- How failed refreshes are handled.
- How threads interact with cached snapshots.

F. INTERVIEW QUESTIONS

Prepare at least:

30 basic questions.
30 intermediate questions.
20 advanced questions.

Include answers.

Cover both general backend/system design topics and the actual FeatureFlow implementation.

G. CODE WALKTHROUGH

Identify major files.

Explain:
- Responsibilities.
- Important classes.
- Important functions.
- Data flow.
- Evaluation flow.
- Configuration update flow.
- SDK refresh flow.

H. TRADE-OFFS

Explain:
- Local versus remote evaluation.
- Polling versus push delivery.
- SHA-256 versus other hashing methods.
- Deterministic assignment versus random assignment.
- In-memory cache versus repeated API requests.
- Versioned snapshots versus mutable configuration.
- Admin API keys versus full user authentication.

I. HONEST LIMITATIONS

Explain what the first release does not support.

Do not describe unimplemented features as completed.

============================================================
25. DEPLOYMENT AND REPRODUCIBILITY
============================================================

Provide:
- Dockerfile.
- Docker Compose.
- PostgreSQL service.
- Persistent volumes.
- Health checks.
- Environment configuration.
- API service.
- Dashboard service.
- Example application service.
- Database migrations.
- Demo seed process.

A fresh developer must be able to start the project using the README.

Provide exact commands for:
- Installation.
- Starting all services.
- Stopping services.
- Applying migrations.
- Seeding example data.
- Running the demo application.
- Executing tests.
- Running linting.
- Viewing logs.
- Resetting demo data.

Create a GitHub Actions workflow that:
- Installs dependencies.
- Starts a PostgreSQL test service.
- Runs migrations.
- Runs linting.
- Runs unit and integration tests.

Never commit environment secrets.

============================================================
26. DEVELOPMENT MILESTONES
============================================================

Implement in this order.

MILESTONE 1: FOUNDATION
- Repository setup.
- Dependencies.
- Environment variables.
- Database setup.
- Models.
- Migrations.
- Health APIs.

MILESTONE 2: ENVIRONMENTS AND FLAGS
- Environment CRUD.
- Flag CRUD.
- Environment-specific configurations.
- Database constraints.

MILESTONE 3: TARGETING ENGINE
- Context model.
- Conditions.
- Rule priority.
- Evaluation logic.
- Unit tests.

MILESTONE 4: DETERMINISTIC ROLLOUT
- Hashing.
- Stickiness.
- Bucket calculation.
- Percentage thresholds.
- Cohort consistency tests.

MILESTONE 5: SDK CONFIGURATION API
- Environment authentication.
- Configuration serialization.
- Versioning.
- ETag.
- Conditional retrieval.

MILESTONE 6: PYTHON SDK
- Client.
- Local evaluator.
- Cache.
- Background polling.
- Thread safety.
- Failure handling.

MILESTONE 7: HISTORY AND ROLLBACK
- Configuration revisions.
- Audit events.
- Rollback.
- Version conflicts.

MILESTONE 8: DASHBOARD
- Overview.
- Flags.
- Environments.
- Targeting.
- Simulator.
- History.
- Audit log.
- SDK settings.

MILESTONE 9: DEMO APPLICATION
- E-commerce checkout demo.
- Real SDK integration.
- Multiple user contexts.
- Environment switching.

MILESTONE 10: VERIFICATION AND DELIVERY
- Unit tests.
- Integration tests.
- Security tests.
- End-to-end tests.
- Docker execution.
- Documentation.
- Final report.

After each milestone:
1. Execute the relevant tests.
2. Fix defects.
3. Update PROJECT_PLAN.md.
4. Keep the application runnable.

Do not move ahead with a broken foundational milestone.

============================================================
27. ACCEPTANCE CRITERIA
============================================================

The project is complete only when the following workflows work.

WORKFLOW 1:
An administrator creates a feature flag.

WORKFLOW 2:
An administrator configures the flag separately for development, staging, and production.

WORKFLOW 3:
An administrator creates a 10% rollout for production.

WORKFLOW 4:
A Python application loads the FeatureFlow SDK and evaluates the feature flag locally.

WORKFLOW 5:
The same user receives the same rollout decision on repeated requests and across SDK instances.

WORKFLOW 6:
Increasing rollout from 10% to 25% expands the eligible cohort without randomly reshuffling previous users, as long as the rollout salt is unchanged.

WORKFLOW 7:
A user attribute targeting rule grants access to selected users.

WORKFLOW 8:
Changing a flag generates a new configuration version and audit record.

WORKFLOW 9:
The SDK refreshes its configuration and uses the new configuration without application redeployment.

WORKFLOW 10:
The kill switch disables a feature and the connected SDK observes the new configuration within the documented polling interval.

WORKFLOW 11:
A previous configuration can be restored through rollback, creating a new revision.

WORKFLOW 12:
The rollout simulator uses the actual SDK evaluation engine.

WORKFLOW 13:
The example checkout application changes behavior after a flag configuration is updated without changing its application source code.

WORKFLOW 14:
All applicable tests run and the final verification report is accurate.

============================================================
28. DEVELOPMENT BEHAVIOUR
============================================================

Follow these rules throughout implementation.

1. Build the actual application, not just a plan.

2. Do not stop after creating the folder structure.

3. Do not leave placeholder functions for major functionality.

4. Do not generate hardcoded dashboard results.

5. Do not generate random rollout assignments.

6. Do not use Python hash() for deterministic bucketing.

7. Do not make an HTTP call for every SDK flag evaluation.

8. Do not store raw SDK keys in the database.

9. Do not expose admin keys through the SDK.

10. Do not let rollback decrease configuration versions.

11. Do not ignore concurrency problems.

12. Do not swallow exceptions silently.

13. Do not remove failing tests just to make the suite pass.

14. Do not claim that code works without executing it.

15. Do not overcomplicate the application with unnecessary technology.

16. Use a smaller set of complete, tested features rather than many unfinished features.

17. Keep important code readable and documented.

18. Use available coding tools to inspect, execute, debug, and verify the system.

19. If the environment blocks a task, report the exact blocker and continue with other work.

20. Use AI credits efficiently. Avoid redundant rewrites and unnecessary repeated tool operations. Prioritize implementation, debugging, integration testing, and technical documentation rather than attempting to consume credits artificially.

============================================================
29. FINAL DELIVERY REPORT
============================================================

At completion, provide a final report containing:

1. Product summary.
2. Implemented features.
3. Architecture.
4. Repository structure.
5. Database schema.
6. API endpoints.
7. SDK interface and example usage.
8. Rollout algorithm.
9. Targeting engine.
10. Versioning and rollback.
11. Dashboard pages.
12. Demo application.
13. Tests executed.
14. Test results.
15. Coverage report where available.
16. Lint and static-check results.
17. Docker execution results.
18. Problems discovered and fixed.
19. Remaining limitations.
20. Exact startup instructions.
21. Files created or modified.
22. Recommended future development.

Clearly distinguish:

- Implemented and verified.
- Implemented but not fully verified.
- Not implemented.

Do not exaggerate the project's completeness.

============================================================
START NOW
============================================================

First inspect the actual repository and execution environment.

Then create PROJECT_PLAN.md.

Implement FeatureFlow milestone by milestone.

Do not respond with only a plan.

Do not ask me to manually implement individual components.

Create the repository files, implement the product, start the services, execute the tests, fix defects, perform three rounds of verification, and finish the documentation.

The final deliverable must be a working and demonstrable feature flag management platform with a reusable Python SDK and a complete interview guide.
