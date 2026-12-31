# Evaluation engine

The implementation is `featureflow_sdk/evaluator.py`; the API serializes
database records into this wire schema, the SDK calls it locally, and simulator
routes call the same function.

## Decision order

1. An absent flag returns the caller's default.
2. A disabled environment configuration returns the off value immediately.
3. Enabled rules are sorted by ascending priority. Their conditions use AND
   semantics. The first matching rule is authoritative.
4. A matching rule with a percentage requires its configured stickiness
   attribute. A missing identity safely excludes the user; it is never replaced
   by random state. A matched rule returns its configured value.
5. If no rule matches, optional base rollout is checked; otherwise the
   environment's configured default value is returned.

`BOOLEAN` off is `false`; a JSON flag uses the caller's fallback when disabled
or excluded. Applications should pass an explicit default of the expected type.

## Conditions

Supported operators: `EQUALS`, `NOT_EQUALS`, `IN`, `NOT_IN`, `CONTAINS`,
`GREATER_THAN`, `GREATER_THAN_OR_EQUAL`, `LESS_THAN`, `LESS_THAN_OR_EQUAL`,
`EXISTS`, and `NOT_EXISTS`. Missing or null attributes do not satisfy ordinary
comparisons. `EXISTS` checks for a present non-null value. `NOT_EXISTS` checks
the inverse. Equality requires the same Python value type; numeric ordering
accepts integer/float values but rejects booleans. String comparisons require
strings. No expression language or `eval()` is used. Rules are limited to 100
per flag configuration, conditions to 20 per rule.

## Stable rollout

For environment salt `S`, feature key `F`, and identity `U`:

```text
digest = SHA256(UTF8(S + ":" + F + ":" + U))
bucket = integer(first 8 digest bytes) modulo 10,000
enabled when bucket < percentage * 100
```

For example, `bucket = 742` participates in a 10% rollout (threshold 1,000),
while `bucket = 1,250` does not. Every assignment in the 10% cohort is also in
25% (threshold 2,500) and 50% (threshold 5,000), provided salt, flag key, and
identity stay fixed. Buckets are stable across process restarts and machines
because SHA-256 is specified and no Python process hash is used. The modulo
mapping is deterministic; its tiny modulo bias is immaterial at this scale.

## Edges and failure safety

Percentages validate from 0 through 100. At 0, no bucket is eligible; at 100,
all valid identities are eligible. Missing/non-scalar identities return the
safe off value. Invalid/missing attributes do not accidentally match. The SDK
validates config shape before swapping snapshots. Its caller defaults cover
missing/stale configuration; evaluation details explain the selected path.
