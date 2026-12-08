# Current Status

**Source inspection date:** 2026-12-08. **Status basis:** source inspection, full backend test suite (86 tests), and read-only inspection of the configured SQLite database.

TrendScope remains a local M1/M2 foundation prototype with the M1.5 reliability baseline reported in the 2026-11-26 handoff. Current code contains a FastAPI service, React/TypeScript/Vite UI, SQLAlchemy with SQLite, Alembic migrations, Roblox and Fortnite adapters, and an in-process APScheduler. The UI is a dashboard/game-library foundation; most destinations are placeholders.

## M2 data infrastructure status

- SQLite is the only configured application persistence path. Startup uses `Base.metadata.create_all()`; the Alembic environment at `backend/migrations/` manages schema migrations (see `backend/MIGRATIONS_README.md`).
- PostgreSQL and DuckDB/Parquet are target architecture only; they are not wired into the application.
- Database- and ORM-independent observation and collection contracts exist in `backend/app/domain/data_contract.py`. `backend/app/collectors/service.py` maps normalized metrics, projects them into existing `GameSnapshot` columns, and persists observation records and collection outcomes through `ObservationRepository`.
- The initial Alembic migration `20261128_01` created the `observations` and `collection_outcomes` tables and is applied to the production database (verified 2026-12-08; 7 observations and 7 outcomes stored). A pre-migration backup exists at `data/database/trendscope.db.pre-alembic.bak`.
- Duplicate delivery is an idempotent no-op and conflicting delivery is rejected at the storage layer. Append-only history is intended but not yet enforced by constraints.
- The current snapshot model mixes platform metrics. Collection floors timestamps to the hour, so an observation may be discarded within the same game/hour bucket. The current implementation does not enforce append-only history.
- Provider adapters are partial and best-effort. Roblox search/favorites/votes and Fortnite 24-hour metrics HTTP failures now reach collection outcomes. Endpoint schemas, live provider behavior, pagination, retries, and rate-limit handling remain incomplete or unverified.
- No functioning analytics engine or AI provider abstraction is present.

## Verification freshness

All **86 backend tests** passed on 2026-12-08 with the root `.venv`, including observation-repository, migration, and pipeline tests. No live providers were contacted. OpenSpec spec validation passed for all 4 main specs. Stored observations are not yet exposed through API schemas.

See [current implementation details](knowledge/architecture/current-implementation.md), [data model/history](knowledge/architecture/data-model-and-history.md), and [provider notes](knowledge/architecture/platform-adapters.md). The dated M1.5 inspection remains in [historical notes](knowledge/observations/2026-11-26-project-inspection.md).
