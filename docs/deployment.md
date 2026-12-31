# Deployment

For local use, `docker compose up --build -d` starts PostgreSQL, migrates its
schema, seeds the demo once, then starts API, Streamlit, and SDK-backed demo.
Named volumes persist database data and the one-time local demo key. Configure
`ADMIN_API_KEY`, `POSTGRES_PASSWORD`, SDK refresh/staleness, and public URLs via
`.env`; `.env.example` documents variables. The API waits for PostgreSQL health
before migration/start, and its readiness endpoint checks database access.

For production, use PostgreSQL backups, TLS termination, a strong management
credential or real identity provider, secret injection for SDK credentials,
and managed process supervision. Run `alembic upgrade head` as a deployment
migration step before application start. Poll-based kill-switch propagation
requires connected SDKs and is bounded by their refresh interval, not an
instantaneous push guarantee.
