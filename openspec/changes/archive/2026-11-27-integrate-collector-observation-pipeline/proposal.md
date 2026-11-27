# Proposal

## Why

The database-independent mapper is not used by production collection, and adapters discard several HTTP failures. Collection runs can therefore report success after incomplete collection, while `GameSnapshot` still receives platform-shaped dictionaries.

## What Changes

- Pass expected metric keys with normalized collector results.
- Record swallowed Roblox search, favorites, and votes failures and Fortnite metrics failures.
- Map normalized metrics to observations before projecting values into the existing hourly `GameSnapshot` columns.
- Build collection outcomes and surface partial failures through existing `CollectorRun.status` and `CollectorRun.error` fields.
- Keep API response shapes, snapshot columns, hourly deduplication, raw payloads, and successful refresh behavior unchanged.
- Add no migration or production persistence for observation records.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `collector-observation-mapping`: Integrate mapping and collection outcomes into production collection while preserving legacy snapshot and API contracts.

## Impact

- Backend collector DTOs, Roblox and Fortnite adapters, collection orchestration, and isolated integration tests.
- Existing SQLite models and API response schemas remain unchanged. Partial runs use an additive `partial` status value and retain details in the existing error field.
