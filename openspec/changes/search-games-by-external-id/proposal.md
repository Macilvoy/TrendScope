# Proposal

## Why

The game list API accepts a search term but only checks game names, while the frontend labels its search as supporting names and IDs. Matching external IDs makes the API behavior useful for finding Roblox experiences and Fortnite islands by their provider identifier.

## What Changes

- Extend `/api/games?search=` to match `Game.external_id` as well as `Game.name`.
- Preserve existing platform, watched, ordering, limit, and offset filters.

## Capabilities

### New Capabilities

- `games-library-search`: Search library records by display name or external ID.

### Modified Capabilities

None.

## Impact

- `backend/app/main.py` game-list query.
- `backend/tests/test_api.py` API search coverage.
- No schema, provider, persistence, or frontend changes.
