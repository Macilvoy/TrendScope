---
id: TS-KB-20261127-current-implementation
title: Current implementation
type: semantic
status: verified
created_at: 2026-11-26
updated_at: 2026-11-27
source:
  - ../../backend/app/main.py
  - ../../backend/app/database.py
  - ../../backend/app/models.py
  - ../../backend/app/collectors/service.py
  - ../../backend/app/scheduler.py
  - ../../frontend/src/App.tsx
evidence:
  - "main.py defines API routes and create_app(), with table creation and scheduler lifecycle controlled at app startup."
  - "database.py configures SQLAlchemy with SQLite by default."
  - "App.tsx shows an empty history state when no trend series is available."
confidence: high
scope: current-project
related:
  - ./data-model-and-history.md
  - ./collection-pipeline.md
  - ./platform-adapters.md
supersedes: []
---

## Verified fact

As inspected on 2026-11-27, the current application is a local M1 prototype with the M1.5 reliability baseline reported in the dated handoff. The React/TypeScript/Vite SPA calls FastAPI. SQLAlchemy persists to SQLite. Roblox and Fortnite adapters feed a shared collector service, and APScheduler runs interval jobs inside the API process. API routes currently live in `backend/app/main.py`.

The app factory accepts a database engine and flags controlling table creation and scheduler startup. Test fixtures use temporary SQLite databases and disable scheduler side effects. Production startup creates tables with `Base.metadata.create_all()` and may start the scheduler.

The frontend implements an overview/dashboard and game-library foundation. The chart panel shows “No trend series available yet” until stored history is available; it does not currently render the old sample trend values. Navigation items do not establish that their named modules are implemented. Most destinations still show the library foundation.

The current API supports health, dashboard summary, game list/create/detail/snapshots, game refresh/watch toggle, watchlist list/create/link, collector run, and collector status. Watchlist-member inspection/removal is not exposed. The snapshots endpoint has a row limit but no cursor/time pagination and returns no raw provenance payload. The API has no authentication, authorization, explicit request throttling, or versioning; it is intended for loopback use.

## Absent from current implementation

There is no functioning analytics engine, AI provider abstraction, PostgreSQL application backend, DuckDB/Parquet pipeline, Alembic environment, or pywebview desktop shell. These are planned or absent; see [target architecture](target-architecture.md).

## Evidence boundary

This is a source inspection, not proof of live provider availability or database contents. The current database was not opened during the 2026-11-27 documentation audit. Dated test/build results are recorded in [CURRENT_STATUS.md](../../CURRENT_STATUS.md) and [the M1.5 checkpoint](../sessions/2026-11-26-m15-checkpoint.md).
