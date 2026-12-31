# API guide

FastAPI's OpenAPI page is at `/docs`. Management requests include
`X-Admin-API-Key`; SDK requests use `Authorization: Bearer <environment-sdk-key>`.

Implemented routes:

- `GET /health`, `GET /ready`
- `GET|POST /api/environments`, `GET|PATCH|DELETE /api/environments/{id}`,
  `POST /api/environments/{id}/clone`
- `GET|POST /api/flags`, `GET|PATCH|DELETE /api/flags/{id}`,
  `POST /api/flags/{id}/archive`
- `GET /api/environments/{id}/flags`,
  `GET|PUT /api/environments/{id}/flags/{flag_id}`
- `GET|POST /api/flags/{id}/rules`, `PATCH|DELETE /api/rules/{id}`,
  `POST /api/rules/reorder`
- `GET|POST /api/environments/{id}/sdk-keys`,
  `POST /api/sdk-keys/{id}/rotate`, `POST /api/sdk-keys/{id}/revoke`
- `GET /api/environments/{id}/revisions`, `GET /api/revisions/{id}`,
  `POST /api/revisions/{id}/rollback`, `GET /api/audit`
- `POST /api/simulator/evaluate`, `POST /api/simulator/bulk-evaluate`
- `GET /sdk/v1/config`, `GET /sdk/v1/health`

Collection endpoints support bounded limit/offset pagination. Configuration
updates may include `expected_version`; stale versions return 409. SDK config
delivery uses ETag/If-None-Match and responds 304 for an unchanged version.
Bulk simulator `enabled` counts true results for BOOLEAN flags. For JSON flags,
it counts evaluations that received a configured value through a matching rule
or default/rollout path; it does not infer enablement from whether the JSON
value happens to be truthy. Kill-switch, rollout-miss, and unavailable results
are counted as disabled.
