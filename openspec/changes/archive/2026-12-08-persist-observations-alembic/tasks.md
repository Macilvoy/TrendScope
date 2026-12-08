# Tasks

## 1. Alembic environment and dependency

- [x] 1.1 Add `alembic` to `backend/requirements.txt` (or `pyproject.toml`) and verify it installs in the project `.venv` without conflicts (`pip install alembic` succeeds, `alembic --version` runs).
- [x] 1.2 Initialize an Alembic environment targeting `app.database.Base`; verify the migration env and `backend/alembic.ini` exist and Alembic runs against the configured database. **Deviation:** the environment lives at `backend/migrations/` (not `backend/alembic/`); see `backend/MIGRATIONS_README.md`.

## 2. Database backup and migration

- [x] 2.1 Inspect the configured SQLite database schema and row counts; record any unexpected state; verify the inspection produces no errors.
- [x] 2.2 Create a file-system copy of the configured database and verify the copy is readable. Backup exists at `data/database/trendscope.db.pre-alembic.bak`.
- [x] 2.3 Write the initial Alembic migration (`backend/migrations/versions/20261128_01_observation_tables.py`) using `op.create_table()` to add `observations` and `collection_outcomes` tables with all contract fields; verify the migration applies cleanly and pre-existing tables are unchanged (it is idempotent for tables created by `create_all()`; downgrade is a deliberate no-op).
- [x] 2.4 Apply the same migration to the configured database and verify post-migration state: `alembic_version` = `20261128_01`; `observations` and `collection_outcomes` present and populated (7 rows each as of 2026-12-08).

## 3. SQLAlchemy observation models

- [x] 3.1 Add `backend/app/observations/models.py` with SQLAlchemy ORM classes `ObservationRecord` and `CollectionOutcomeRecord` whose columns match the Alembic migration.
- [x] 3.2 Register the new models in `Base.metadata` so future `create_all()` or Alembic autogenerate calls see them.

## 4. ObservationRepository

- [x] 4.1 Add `backend/app/observations/repository.py` with `ObservationRepository.save_observations(...)`: `INSERT OR IGNORE` with read-back field comparison and a domain conflict error on mismatch; stores the `CollectionOutcome`.
- [x] 4.2 Add focused persistence tests using a temporary SQLite database with the Alembic migration applied. **Deviation:** tests live in `backend/tests/test_observation_repository.py`, `test_migrations.py`, and `test_collection_pipeline.py` (not a single `test_observation_persistence.py`); all pass.

## 5. Wire repository into collection service

- [x] 5.1 Update `backend/app/collectors/service.py` to persist via `ObservationRepository` after each `build_collection_outcome()` in both the scheduled loop and manual refresh; log ERROR and continue on persistence failure.
+- [x] 5.2 Add an end-to-end service to mapper to repository test using a temporary database with the Alembic migration applied (in `test_collection_pipeline.py`).

## 6. Integration verification

- [x] 6.1 Run the full backend test suite (`backend/tests/`) with the root `.venv` from `backend/`: **86/86 passed** on 2026-12-08, including all new persistence tests.
- [x] 6.2 Inspect the final Git diff: change committed as `0e54622`; contains only expected new files plus targeted edits to `service.py`, `main.py`, `requirements.txt`, and tests.

## Workflow follow-up

- [x] Update `CURRENT_STATUS.md`, `HANDOFF.md`, and `knowledge/architecture/data-contract.md` with the verified persistence state after implementation is complete.
- [x] Archive this change after implementation and verification are confirmed.
