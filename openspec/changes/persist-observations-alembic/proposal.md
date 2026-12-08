# Proposal

## Why

Observation records are currently transient: the collector-observation pipeline maps provider results to domain contracts but never persists them. Without storage, historical metric data is lost on every collection cycle, blocking any timeline, ranking, or trend analysis. This change wires the existing domain contracts into the SQLite database under a migration-managed schema, completing the data foundation for M2 market intelligence.

## What Changes

- Add Alembic to the project and initialize a migration environment targeting the existing SQLite database.
- Add an `observations` table: stores persisted `Observation` records (all contract fields: id, platform, provider entity id, metric key, unit, quality, value state, numeric value, source, collection id, observed\_at, processed\_at, raw payload).
- Add a `collection_outcomes` table: stores persisted `CollectionOutcome` records (collection id, platform, source, started\_at, completed\_at, status, failure JSON).
- Add a production `ObservationRepository`: persists observations with duplicate-idempotent and conflict-reject semantics defined by the data contract.
- Wire the repository into `CollectionService`: after each successful mapping call, persist the resulting observations and outcome.
- Inspect and backup the existing SQLite database before applying any migration; test against a copy first.
- Add focused tests: verify persistence round-trips, duplicate/conflict semantics, and partial-failure outcome storage through temporary SQLite using the same Alembic migration.

## Capabilities

### New Capabilities

- `observation-persistence`: Production storage of normalized observation records and collection outcomes with idempotent delivery, conflict rejection, and append-only history semantics.

### Modified Capabilities

- `observation-data-contract`: Add a persistence requirement — an `ObservationRepository` MUST enforce the duplicate-idempotent and conflict-reject semantics defined by the contract when writing to production storage.

## Impact

- **Backend:** `backend/app/models.py` or new `backend/app/observations/models.py` (new SQLAlchemy models); new `backend/app/observations/repository.py`; `backend/app/collectors/service.py` (wire repository call); `backend/app/database.py` (Alembic target metadata).
- **Migrations:** New `backend/alembic/` environment; initial migration script adding `observations` and `collection_outcomes` tables.
- **Tests:** New `backend/tests/test_observation_persistence.py`; existing `conftest.py` temporary-database fixture extended to run Alembic migrations.
- **Dependencies:** `alembic` added to project requirements.
- **Data safety:** Existing `games`, `game_snapshots`, `watchlists`, `watchlist_games`, `discovery_events`, and `collector_runs` tables are not changed. No existing data is migrated or removed.
