# Proposal

## Why

Current snapshots combine platform metrics, use hourly timestamps as deduplication identity, and omit explicit units, quality, and processing provenance. M2 needs a database-independent observation contract before storage work can preserve observation identity and value state safely.

## What Changes

- Define database-independent contracts for metric observations and collection outcomes.
- Specify duplicate identity, timestamp meanings, units, quality/provenance requirements, and value states.
- Test serialization and duplicate semantics through an isolated SQLite test adapter.
- Keep production schema, collectors, APIs, providers, and dependencies unchanged.
- Defer production persistence, migration/import, PostgreSQL, DuckDB/Parquet, and provider metric mapping.

## Capabilities

### New Capabilities

- `observation-data-contract`: Platform-neutral observation and collection outcome semantics.

### Modified Capabilities

None.

## Impact

- New backend domain contracts and focused tests using temporary SQLite only as a test adapter.
- No production database schema or stored data changes.
- No collector, API, provider, frontend, dependency, or production persistence changes.
