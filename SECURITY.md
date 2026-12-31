# Security

## Credentials and environment scope

Management endpoints require a separately configured `ADMIN_API_KEY` in the
`X-Admin-API-Key` header. The dashboard reads its key from
`DASHBOARD_API_KEY`. SDK keys are unpredictable values generated from
`secrets.token_urlsafe`, stored only as SHA-256 digests, and scoped to one
environment. A raw SDK key appears once in its create/rotate response; active
key listings never return it. Rotation revokes the old key and returns a new
one; revoked keys cannot fetch configuration.

SDK requests cannot use administrator credentials to access management
capabilities. Configuration delivery resolves the SDK key's environment and
returns only that environment's active flag configuration, version, and
rollout salt.

## Handling secrets

Use long random values through environment configuration or a secret manager.
Never commit `.env`, raw SDK keys, or credentials. The local Compose demo stores
its one-time development SDK key in a private named volume so the demo process
can read it. This convenience is only for local use; deployers should inject
SDK credentials through an orchestrator secret mechanism and not expose
server-side SDK keys to browsers.

Credentials are not written to application log messages or audit snapshots.
Audit events contain configuration changes, not key values. API failures avoid
echoing submitted credentials.

## Context and rule safety

Evaluation context is supplied by the consuming application and is not
transmitted during local evaluations. Treat user attributes as potentially
sensitive: only use necessary, non-sensitive attributes and do not log them.
Targeting is declarative validated JSON; arbitrary Python or user-supplied code
is never executed. Comparison operators fail closed on missing/incompatible
values.

## Limitations

The first release uses a shared administrator key, not individual user
accounts, role-based authorization, or per-user audit identity. SDK key digests
are indexed for lookup; this is credential authentication, not an interactive
password scheme. No built-in TLS termination, distributed rate limiting, or
secret rotation service is included; deploy behind TLS and add a mature identity
provider before exposing administration publicly. SHA-256 is used as a
deterministic bucketing primitive, not as a password hash.
