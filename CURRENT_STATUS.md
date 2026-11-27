# Current Status

**Source inspection date:** 2026-11-27. **Status basis:** source inspection and full focused test suite (71 tests); no app was started and no production database contents were inspected for this update.

TrendScope remains a local M1 foundation prototype with the M1.5 reliability baseline reported in the 2026-11-26 handoff. Current code contains a FastAPI service, React/TypeScript/Vite UI, SQLAlchemy with SQLite, Roblox and Fortnite adapters, and an in-process APScheduler. The UI is a dashboard/game-library foundation; most destinations are placeholders.

## M2 data infrastructure status

- SQLite is the only configured application persistence path. Startup uses `Base.metadata.create_all()`; no Alembic environment or migrations are present.
- PostgreSQL and DuckDB/Parquet are target architecture only; they are not wired into the application.
- Database- and ORM-independent observation and collection contracts exist in `backend/app/domain/data_contract.py`. `backend/app/collectors/service.py` now maps normalized metrics before projecting them into existing `GameSnapshot` columns. Observation records remain transient; production observation persistence is not configured. No schema changes were made.
- The current snapshot model mixes platform metrics. Collection floors timestamps to the hour, so an observation may be discarded within the same game/hour bucket. The current implementation does not enforce append-only history.
- Provider adapters are partial and best-effort. Roblox search/favorites/votes and Fortnite 24-hour metrics HTTP failures now reach collection outcomes. Endpoint schemas, live provider behavior, pagination, retries, and rate-limit handling remain incomplete or unverified.
- No functioning analytics engine or AI provider abstraction is present.

## Verification freshness

All **71 tests** passed on 2026-11-27 (28 collector/pipeline/mapping, 24 data-contract and SQLite adapter, 11 API including external-ID search coverage). No live providers were contacted. No model, schema, or migration changes were made. Strict OpenSpec validation passed for all changes. Current production database contents are unknown because this update did not inspect the database.

See [current implementation details](knowledge/architecture/current-implementation.md), [data model/history](knowledge/architecture/data-model-and-history.md), and [provider notes](knowledge/architecture/platform-adapters.md). The dated M1.5 inspection remains in [historical notes](knowledge/observations/2026-11-26-project-inspection.md).
