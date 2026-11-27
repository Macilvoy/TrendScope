# Design

## Context

See [proposal.md](proposal.md) for motivation. Production collection currently writes normalized metric dictionaries directly into `GameSnapshot`. The schema already stores all snapshot fields and has a per-game hourly uniqueness constraint. `CollectorRun` already stores status, completion time, and error text. See [specs](specs/collector-observation-mapping/spec.md) for compatibility requirements.

## Goals / Non-Goals

**Goals:**

- Route both scheduled collection and single-game refresh metrics through the existing mapper.
- Preserve currently swallowed adapter request failures through the collection outcome.
- Project mapped values into the current snapshot fields without changing snapshot persistence behavior.

**Non-Goals:**

- Persist `Observation` rows or change SQLAlchemy models, database schema, or migration state.
- Change provider endpoints, retries, pagination, scheduler cadence, or collection limits.
- Add API fields or change the single-game refresh response shape.

## Decisions

1. **Keep the mapper as the boundary and use a legacy snapshot projector.** `_upsert_game()` maps each result, then projects observed values to the existing snapshot columns. Missing and invalid values project to `None`. Fortnite canonical `recommendations` maps back to the legacy `likes` column. Snapshot hourly bucketing, duplicate lookup, source, raw JSON, and insert condition stay unchanged. Persisting observations was rejected because it requires a schema change and migration.

2. **Declare expected metrics on `NormalizedGame`.** Adapters provide the keys requested for that result. Roblox discovery expects `ccu`; Roblox game fetch expects `ccu`, `visits`, `favorites`, `likes`, and `dislikes`; Fortnite island discovery expects none; Fortnite metrics fetch expects its seven normalized metric keys. This avoids inferring collection coverage from missing dictionary entries.

3. **Keep structured failures on the collector instance.** Each run creates one collector, so an in-memory list of `CollectionFailure` records has the same lifecycle as that collection. Adapters append request-scoped failures for Roblox discovery queries and item-scoped failures for per-game metric sub-requests. The orchestration adds item failures for caught watched-game exceptions and request failures for fatal discovery errors. A result envelope or a new database table would add more interface or schema surface.

4. **Use existing run fields for outcome visibility.** Convert outcomes into existing `CollectorRun` fields: `success` remains `success`, `partial` becomes `partial`, and `failed` remains legacy `error`. Join failure details into `CollectorRun.error`. Keep `/api/collectors/run` result dictionaries and `/api/collectors/status` fields unchanged. Manual refresh keeps its boolean response and logs outcome failures because it has no `CollectorRun` row.

5. **Count successfully processed normalized items.** Increment after each discovery or watched item is upserted. Failures plus a positive count yield a partial outcome; failures with zero processed items yield failed. A successful empty discovery with no failures remains success.

## Risks / Trade-offs

- [A later consumer may expect all-failed runs to use contract status `failed`] → Preserve API compatibility by translating only at the existing `CollectorRun.status` boundary; keep the in-memory outcome status canonical.
- [Some provider parse errors are not HTTP errors] → Keep this change limited to currently swallowed HTTP/status failures. Surface additional schema failures in a follow-up if evidence warrants it.
- [Mapped observations are not durable] → Use the mapper for validation and compatibility projection now; persist observations only in a separately approved migration change.
- [Manual refresh has no stored outcome] → Build the same outcome and log failures while retaining the existing boolean response.

## Migration Plan

No migration. Existing database models and rows remain unchanged. Rollback consists of reverting the adapter and service integration while preserving the current snapshot schema.
