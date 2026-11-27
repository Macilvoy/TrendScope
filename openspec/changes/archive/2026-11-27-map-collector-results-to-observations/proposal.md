# Proposal

## Why

Collectors currently pass platform-shaped metric dictionaries into a mixed `GameSnapshot`. The new observation contracts have no mapping layer, so collector data cannot carry per-metric identity, units, value state, or collection outcome without coupling contract work to production storage.

## What Changes

- Add a database-independent mapping boundary for `NormalizedGame` results and collection metadata.
- Define platform-aware mappings for metrics currently emitted by Roblox and Fortnite collectors.
- Generate deterministic observation IDs from collection identity and metric identity.
- Represent expected but omitted or null metrics as `missing`; retain zero as observed.
- Build collection outcomes from explicit request- and item-scoped failures.
- Keep collectors, orchestration, production persistence, APIs, and database schema unchanged.

## Capabilities

### New Capabilities

- `collector-observation-mapping`: Map normalized platform results and collection context into platform-neutral observations and collection outcomes.

### Modified Capabilities

None.

## Impact

- New pure backend mapping module and focused unit tests.
- Uses existing `NormalizedGame` and data contract types.
- No production database, schema, collector behavior, API, dependency, or provider changes.
