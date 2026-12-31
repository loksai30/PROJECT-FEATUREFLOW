# Database schema

The Alembic baseline migration creates:

- `environments`: unique name, active status, monotonically increasing
  configuration version, rollout salt, and timestamps.
- `feature_flags`: unique key, name, type, owner, tags, archive state, and
  timestamps.
- `environment_flag_configs`: one unique configuration per environment/flag,
  enabled kill switch, JSON default, optional percentage, and stickiness key.
- `targeting_rules`: ordered conditions and result for a flag configuration.
- `sdk_keys`: environment relationship, one-way key digest, active/revoked
  lifecycle timestamps.
- `configuration_revisions`: unique environment/version and immutable snapshot.
- `audit_events`: action, environment/flag association, prior/current data,
  actor label, and timestamp.

Foreign keys, uniqueness, indexes, and cascading behavior are declared in
SQLAlchemy models and migrations. JSON columns use SQLAlchemy's portable JSON
type (stored as PostgreSQL JSON); production migrations, not application
`create_all`, own schema changes.
