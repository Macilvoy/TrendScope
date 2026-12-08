# Design

## Context

The domain contracts (`Observation`, `CollectionOutcome`, `CollectionFailure`) exist in `app.domain.data_contract` with no SQLAlchemy imports. The mapper (`app.collectors.observation_mapping`) converts `NormalizedGame` results into `Observation` records and is already called in `app.collectors.service`. The service currently discards the mapped observations after projecting metrics into `GameSnapshot` columns. No Alembic environment exists; the application uses `Base.metadata.create_all()` for schema management. See proposal.md for motivation.

## Goals / Non-Goals

**Goals:**
- Add an Alembic migration environment and an initial migration that adds `observations` and `collection_outcomes` tables to the existing SQLite database.
- Add a production `ObservationRepository` that persists domain contract records with idempotent-duplicate and conflict-reject semantics.
- Wire the repository into `CollectionService` so each collection cycle persists its mapped observations and outcome.
- Add focused tests verifying persistence semantics via temporary SQLite using the same Alembic migration.

**Non-Goals:**
- Migrating or removing existing tables (`games`, `game_snapshots`, `watchlists`, etc.).
- PostgreSQL support (target architecture only; not in this change).
- Exposing observation records through any API endpoint.
- DuckDB/Parquet derived storage.
- Modifying the domain data contract models.

## Decisions

### Keep domain models separate from SQLAlchemy models

**Decision:** Define SQLAlchemy `ObservationRecord` and `CollectionOutcomeRecord` ORM classes in a new `backend/app/observations/models.py`, separate from `backend/app/models.py`. The domain `Observation` and `CollectionOutcome` types in `app.domain.data_contract` remain unchanged with no SQLAlchemy imports.

**Rationale:** Preserves the domain isolation that the data contract spec requires. The mapper and domain code can be tested independently of persistence without any structural change.

**Alternative considered:** Add columns directly to `GameSnapshot`. Rejected because `GameSnapshot` mixes platform metrics in a single row and does not have the identity, unit, quality, or provenance fields required by the contract.

### Use Alembic for schema management

**Decision:** Initialize an Alembic environment at `backend/alembic/` targeting `app.database.Base`. Write an initial migration that adds only the new tables using `op.create_table()`.

**Rationale:** `Base.metadata.create_all()` is underpinned by no migration history, making future schema changes unsafe. Alembic gives each migration a reversible, versioned path. AGENTS.md requires migration safety before any schema change.

**Alternative considered:** Continue with `create_all()` and add the new models to `Base`. Rejected because it creates no migration record, cannot be tested on a database copy, and cannot be rolled back.

### Idempotent-duplicate and conflict-reject semantics at the SQL layer

**Decision:** Use SQLite `INSERT OR IGNORE` for duplicate handling (same `observation_id`, identical payload) and a unique constraint on `observation_id`. Conflict detection (same ID, different payload) is done by reading the stored record after an `IGNORE` and comparing JSON fields. If the stored record differs, raise a domain-level conflict error.

**Rationale:** `INSERT OR IGNORE` is atomic and avoids a read-before-write for the common case (new or exact duplicate). The conflict check requires a read only when the INSERT was ignored, which is rare in normal operation. This matches the behavior already tested in the SQLite test adapter in the previous change.

**Alternative considered:** `INSERT OR REPLACE`. Rejected because it would overwrite the original on conflict, violating the contract requirement.

### Persist observations and outcome at end of collection cycle

**Decision:** `CollectionService` calls `ObservationRepository.save_observations(observations, outcome)` after `build_collection_outcome()`. The call is best-effort: a persistence failure is logged but does not raise into the scheduler or manual refresh path. The existing `CollectorRun` record is not changed.

**Rationale:** Persistence is additive; the existing snapshot projection and `CollectorRun` behavior must be preserved. Making persistence failures fatal would break existing scheduler reliability. Logging the failure preserves observability.

**Alternative considered:** Make persistence failures fatal. Rejected because the existing scheduler loop has no retry; a fatal persistence error would suppress the snapshot write and break the production collection cycle.

### Backup before migration

**Decision:** Before applying the initial migration to the configured database, create a file-system copy of the SQLite database and verify the copy is readable. Document the backup path in the migration plan. Test the migration on the copy first. Only after verification apply to the configured database.

**Rationale:** AGENTS.md and the project data safety rules require a restorable backup and testing on a copy before schema migration.

## Risks / Trade-offs

- **Conflict check is a two-phase read-then-compare:** A very unlikely race (two threads writing the same observation ID with different payloads simultaneously) could result in both reaching the conflict check at the same time. Mitigation: SQLite WAL mode is already enabled; SQLite's serialized write locking makes this safe for the local single-process use case.
- **Best-effort persistence:** A repository write failure during scheduled collection is logged but not surfaced to the scheduler. Mitigation: Logged at ERROR level; monitoring via `CollectorRun` status is preserved. This trade-off is explicitly accepted to protect existing scheduler reliability.
- **Alembic adds a dependency:** `alembic` must be added to project requirements. It is a stable, widely-used library with no secondary conflicts expected.

## Migration Plan

1. Inspect the configured SQLite database schema and row counts; record any unexpected state.
2. Create a file-system copy of the configured database (`*.db` → `*_pre_obs_migration.db`).
3. Apply the Alembic migration to the copy; verify `observations` and `collection_outcomes` tables exist and all pre-existing tables and row counts are unchanged.
4. Apply the migration to the configured database.
5. Verify the same post-migration checks on the configured database.

**Rollback:** `alembic downgrade -1` drops the two new tables. No data in existing tables is affected.

## Open Questions

None. All decisions are resolved and do not change the spec or task breakdown.
