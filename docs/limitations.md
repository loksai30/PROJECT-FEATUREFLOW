# Known limitations

- One shared administrator credential; no user accounts, roles, SSO, or
  per-person authentication.
- Polling-based configuration propagation only; there are no client heartbeat
  metrics or push notifications.
- No evaluation event ingestion, experiment analytics, or traffic charts.
- No reusable targeting segments, percentage ramp automation, or schedule-based
  rollouts.
- Targeting rule editing in the dashboard is a validated JSON rule editor
  rather than a full visual condition builder.
- PostgreSQL is the intended deployment database; SQLite is used for fast
  isolated API/unit tests. There is a PostgreSQL CI smoke check, not a full
  multi-process race/load benchmark.
- The first version does not implement rate limiting, TLS termination, or
  database connection pooling tuning for high-volume production.

These are intentional boundaries for a demonstrable first release, not
implemented features.
