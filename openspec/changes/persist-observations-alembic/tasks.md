# Tasks

## 1. Alembic environment and dependency

- [ ] 1.1 Add `alembic` to `backend/requirements.txt` (or `pyproject.toml`) and verify it installs in the project `.venv` without conflicts (`pip install alembic` succeeds, `alembic --version` runs).
- [ ] 1.2 Initialize an Alembic environment at `backend/alembic/` targeting `app.database.Base`; verify `backend/alembic/env.py` and `alembic.ini` exist and `alembic current` runs without error from the `backend/` directory.

## 2. Database backup and migration

- [ ] 2.1 Inspect the configured SQLite database schema and row counts; record any unexpected state; verify the inspection produces no errors.
- [ ] 2.2 Create a file-system copy of the configured database (`*.db` → `*_pre_obs_migration.db`) and verify the copy is readable (can open it with SQLite).
- [ ] 2.3 Write an initial Alembic migration (`backend/alembic/versions/`) using `op.create_table()` to add `observations` and `collection_outcomes` tables with all contract fields; verify `alembic upgrade head` applies cleanly to the database copy and all pre-existing tables and row counts are unchanged.
- [ ] 2.4 Apply the same migration to the configured database and verify the same post-migration checks pass.

## 3. SQLAlchemy observation models

- [ ] 3.1 Add `backend/app/observations/models.py` with SQLAlchemy ORM classes `ObservationRecord` and `CollectionOutcomeRecord` whose columns match the Alembic migration; verify `from app.observations.models import ObservationRecord, CollectionOutcomeRecord` succeeds in the venv.
- [ ] 3.2 Register the new models in `Base.metadata` so future `create_all()` or Alembic autogenerate calls see them; verify `alembic check` (or equivalent) detects no unresolved schema drift for the new tables.

## 4. ObservationRepository

- [ ] 4.1 Add `backend/app/observations/repository.py` with `ObservationRepository.save_observations(observations, outcome, session)`: stores each `Observation` using `INSERT OR IGNORE`, reads back any ignored row, compares fields, and raises a domain conflict error if they differ; stores the `CollectionOutcome`; verify the module imports without error.
- [ ] 4.2 Add `backend/tests/test_observation_persistence.py` with focused tests using a temporary SQLite database (applying the Alembic migration, not `create_all()`): cover new-observation storage, idempotent-duplicate no-op, conflict rejection (original preserved), running outcome without `completed_at`, partial outcome with failure details, and append-only behavior across two collection cycles; verify all new tests pass.

## 5. Wire repository into collection service

- [ ] 5.1 Update `backend/app/collectors/service.py` to call `ObservationRepository.save_observations(observations, outcome, session)` after each `build_collection_outcome()` call; persist in both the scheduled collection loop and the manual refresh path; on persistence failure, log at ERROR level and continue; verify existing service tests still pass.
- [ ] 5.2 Add a test in `test_observation_persistence.py` (or `test_collection_pipeline.py`) that exercises the full service → mapper → repository path using a temporary database with the Alembic migration applied; verify observations and outcome are stored and retrievable after a simulated scheduled collection.

## 6. Integration verification

- [ ] 6.1 Run the full focused test suite (`backend/tests/`) in the project venv from the `backend/` directory and verify all tests that were passing before this change continue to pass; verify all new persistence tests pass.
- [ ] 6.2 Inspect the final Git diff and verify no unintended changes to existing models, API routers, or existing tests; verify the diff contains only the expected new files and targeted edits to `service.py` and `requirements.txt`.

## Workflow follow-up

- Update `CURRENT_STATUS.md`, `HANDOFF.md`, and `knowledge/architecture/data-contract.md` with the verified persistence state after implementation is complete.
- Archive this change after implementation and verification are confirmed.
